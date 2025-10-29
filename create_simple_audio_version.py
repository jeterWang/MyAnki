import sqlite3
import json
import zipfile
import os
import shutil
from datetime import datetime

def create_simple_audio_version():
    """创建带音频的简单填空题版本"""
    print("创建带音频的TOEFL填空题版本...")

    # 解压原始文件
    with zipfile.ZipFile('../TOEFL__.apkg', 'r') as zip_ref:
        zip_ref.extractall('temp_source')

    # 读取数据库
    conn = sqlite3.connect('temp_source/collection.anki2')
    cursor = conn.cursor()

    # 读取模型信息
    cursor.execute("SELECT models FROM col")
    models_data = cursor.fetchone()[0]
    models = json.loads(models_data)

    # 创建新的填空题模型
    original_model = list(models.values())[0]
    new_model_id = original_model['id'] + 3000000000

    new_model = {
        "css": original_model.get('css', ''),
        "did": None,
        "flds": [
            {"name": "Question", "ord": 0, "sticky": False, "rtl": False, "font": "Arial", "size": 20},
            {"name": "Answer", "ord": 1, "sticky": False, "rtl": False, "font": "Arial", "size": 20},
            {"name": "Audio", "ord": 2, "sticky": False, "rtl": False, "font": "Arial", "size": 20}
        ],
        "id": new_model_id,
        "latexPost": original_model.get('latexPost', ''),
        "latexPre": original_model.get('latexPre', ''),
        "latexsvg": original_model.get('latexsvg', False),
        "mod": int(datetime.now().timestamp()),
        "name": "TOEFL - 填空版(带音频)",
        "req": [
            [0, "all", [0]],
            [1, "all", [1]],
            [2, "any", [2]]
        ],
        "sortf": 0,
        "tmpls": [
            {
                "name": "填空题",
                "qfmt": """<div style="font-size: 20px; text-align: center; margin: 20px;">
{{Audio}}
<div style="margin: 20px 0;">
{{Question}}
</div>
<hr>
<div style="margin-top: 30px;">
请输入英文单词：
</div>""",
                "afmt": """<div style="font-size: 20px; text-align: center; margin: 20px;">
{{Audio}}
<div style="margin: 20px 0;">
{{Question}}
</div>
<hr>
<div style="margin-top: 30px;">
{{type:Answer}}
</div>""",
                "did": None,
                "bqfmt": "",
                "bafmt": "",
                "ord": 0
            }
        ],
        "type": 0,
        "usn": -1,
        "vers": []
    }

    # 更新模型数据
    models[str(new_model_id)] = new_model

    # 获取所有笔记并转换
    cursor.execute("SELECT id, flds FROM notes")
    all_notes = cursor.fetchall()

    # 删除旧笔记和卡片
    cursor.execute("DELETE FROM notes")
    cursor.execute("DELETE FROM cards")
    print(f"清空了原有笔记和卡片")

    # 创建新的笔记
    new_notes = []
    new_cards = []

    # 获取最大ID
    cursor.execute("SELECT MAX(id) FROM notes")
    max_note_id = cursor.fetchone()[0] or 0
    cursor.execute("SELECT MAX(id) FROM cards")
    max_card_id = cursor.fetchone()[0] or 0

    for idx, note in enumerate(all_notes):
        note_id = note[0]
        fields_data = note[1].split('\x1f')

        if len(fields_data) >= 4:
            word = fields_data[0].strip()
            pos = fields_data[1].strip()
            audio_ref = fields_data[2].strip()
            definition = fields_data[3].strip()
            example_en = fields_data[4].strip() if len(fields_data) > 4 else ""

            if not word:
                continue

            # 创建问题
            if definition:
                question = f"根据定义填写单词：\n{definition}"
            elif example_en:
                if word.lower() in example_en.lower():
                    question = f"请填写句子中缺少的单词：\n{example_en.replace(word, '_____')}"
                else:
                    question = f"请根据例句填写单词：\n{example_en}"
            else:
                question = f"请填写单词："

            if pos:
                question += f"\n\n词性：{pos}"

            # 创建新笔记字段
            new_fields = [question, word, audio_ref]

            # 生成新的笔记ID
            new_note_id = max_note_id + idx + 1

            # 创建新笔记
            guid = f"fill_in_blank_{new_note_id}"
            new_note = (
                new_note_id,                    # id
                guid,                           # guid
                new_model_id,                   # mid
                int(datetime.now().timestamp()),# mod
                -1,                             # usn
                "",                             # tags
                '\x1f'.join(new_fields),        # flds
                0,                              # sfld
                0,                              # csum
                0,                              # flags
                ""                              # data
            )
            new_notes.append(new_note)

            # 创建新卡片
            new_card_id = max_card_id + idx + 1
            new_card = (
                new_card_id,                    # id
                new_note_id,                    # nid
                1,                              # did (default deck)
                0,                              # ord (template ordinal)
                int(datetime.now().timestamp()),# mod
                -1,                             # usn
                0,                              # type
                0,                              # queue
                0,                              # due
                0,                              # ivl
                0,                              # factor
                0,                              # reps
                0,                              # lapses
                0,                              # left
                0,                              # odue
                0,                              # odid
                0,                              # flags
                ""                              # data
            )
            new_cards.append(new_card)

            if (idx + 1) % 100 == 0:
                print(f"已处理 {idx + 1} 个单词...")

    # 插入新笔记和卡片
    cursor.executemany("INSERT INTO notes VALUES (?,?,?,?,?,?,?,?,?,?,?)", new_notes)
    cursor.executemany("INSERT INTO cards VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", new_cards)

    # 更新模型
    cursor.execute("UPDATE col SET models = ?", [json.dumps(models)])

    conn.commit()
    conn.close()

    # 创建新的apkg文件
    output_zip = zipfile.ZipFile('../TOEFL_fill_in_blank_with_audio_simple.apkg', 'w', zipfile.ZIP_DEFLATED)

    # 添加数据库文件
    output_zip.write('temp_source/collection.anki2', 'collection.anki2')

    # 添加媒体文件
    output_zip.write('temp_source/media', 'media')

    # 添加所有音频文件
    audio_files = [f for f in os.listdir('temp_source') if f.isdigit()]
    print(f"添加 {len(audio_files)} 个音频文件...")

    for audio_file in audio_files:
        output_zip.write(f'temp_source/{audio_file}', audio_file)

    output_zip.close()

    print(f"转换完成！新文件保存为: TOEFL_fill_in_blank_with_audio_simple.apkg")
    print(f"共转换了 {len(new_notes)} 张卡片，包含 {len(audio_files)} 个音频文件")

    # 清理临时文件
    if os.path.exists('temp_source'):
        shutil.rmtree('temp_source')

if __name__ == "__main__":
    try:
        create_simple_audio_version()
    except Exception as e:
        print(f"发生错误: {e}")
        import traceback
        traceback.print_exc()