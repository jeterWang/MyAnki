import sqlite3
import json
import zipfile
import os
import shutil
from datetime import datetime

def create_cloze_version():
    """创建Cloze填空题版本（在正面就可以输入）"""
    print("创建Cloze填空题版本...")

    # 解压原始文件
    with zipfile.ZipFile('../TOEFL__.apkg', 'r') as zip_ref:
        zip_ref.extractall('temp_cloze')

    # 读取数据库
    conn = sqlite3.connect('temp_cloze/collection.anki2')
    cursor = conn.cursor()

    # 读取模型信息
    cursor.execute("SELECT models FROM col")
    models_data = cursor.fetchone()[0]
    models = json.loads(models_data)

    # 创建Cloze模型
    original_model = list(models.values())[0]
    new_model_id = 1556532380136 + 4000000000

    new_model = {
        "css": """
.card {
  font-family: Arial, sans-serif;
  font-size: 20px;
  text-align: center;
  color: black;
  background-color: white;
  padding: 20px;
}

.cloze {
  font-weight: bold;
  color: blue;
}

.answer-input {
  margin: 30px 0;
}

input {
  font-size: 20px;
  padding: 10px;
  border: 2px solid #2196f3;
  border-radius: 5px;
  text-align: center;
  width: 300px;
}

.definition {
  margin: 20px 0;
  font-size: 18px;
  line-height: 1.6;
}

.pos {
  color: #666;
  font-style: italic;
  margin-top: 10px;
}
        """,
        "did": None,
        "flds": [
            {"name": "Text", "ord": 0, "sticky": False, "rtl": False, "font": "Arial", "size": 20},
            {"name": "Audio", "ord": 1, "sticky": False, "rtl": False, "font": "Arial", "size": 20},
            {"name": "Extra", "ord": 2, "sticky": False, "rtl": False, "font": "Arial", "size": 20}
        ],
        "id": new_model_id,
        "latexPost": "\\end{document}",
        "latexPre": "\\documentclass[12pt]{article}\n\\special{papersize=3in,5in}\n\\usepackage[utf8]{inputenc}\n\\usepackage{amssymb,amsmath}\n\\pagestyle{empty}\n\\setlength{\\parindent}{0in}\n\\begin{document}\n",
        "latexsvg": False,
        "mod": int(datetime.now().timestamp()),
        "name": "TOEFL - 填空题(输入版)",
        "req": [[0, "any", [0]]],
        "sortf": 0,
        "tmpls": [
            {
                "name": "Cloze",
                "qfmt": """{{Audio}}

<div class="definition">
{{cloze:Text}}
</div>

<div class="answer-input">请输入答案：<br>{{type:cloze:Text}}</div>

<div class="extra">{{Extra}}</div>""",
                "afmt": """{{Audio}}

<div class="definition">
{{cloze:Text}}
</div>

<div class="answer-input">{{type:cloze:Text}}</div>

<div class="extra">{{Extra}}</div>""",
                "did": None,
                "bqfmt": "",
                "bafmt": "",
                "ord": 0
            }
        ],
        "type": 1,  # 1 = Cloze类型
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
    max_note_id = 0
    max_card_id = 0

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

            # 创建Cloze格式的文本
            # {{c1::单词}} 表示这是一个填空
            if definition:
                cloze_text = f"根据定义填写单词：\n\n{definition}\n\n答案：{{{{c1::{word}}}}}"
            elif example_en:
                cloze_text = f"根据例句填写单词：\n\n{example_en}\n\n答案：{{{{c1::{word}}}}}"
            else:
                cloze_text = f"请填写单词：{{{{c1::{word}}}}}"

            # 额外信息
            extra = f"词性：{pos}" if pos else ""

            # 创建新笔记字段
            new_fields = [cloze_text, audio_ref, extra]

            # 生成新的笔记ID
            new_note_id = max_note_id + idx + 1

            # 创建新笔记
            guid = f"cloze_{new_note_id}"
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

            # Cloze卡片 - 为每个{{c1::}}创建一张卡片
            new_card_id = max_card_id + idx + 1
            new_card = (
                new_card_id,                    # id
                new_note_id,                    # nid
                1,                              # did (default deck)
                0,                              # ord (cloze number - 1)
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
    output_zip = zipfile.ZipFile('../TOEFL_cloze_input.apkg', 'w', zipfile.ZIP_DEFLATED)

    # 添加数据库文件
    output_zip.write('temp_cloze/collection.anki2', 'collection.anki2')

    # 添加媒体文件
    output_zip.write('temp_cloze/media', 'media')

    # 添加所有音频文件
    audio_files = [f for f in os.listdir('temp_cloze') if f.isdigit()]
    print(f"添加 {len(audio_files)} 个音频文件...")

    for audio_file in audio_files:
        output_zip.write(f'temp_cloze/{audio_file}', audio_file)

    output_zip.close()

    print(f"转换完成！新文件保存为: TOEFL_cloze_input.apkg")
    print(f"共转换了 {len(new_notes)} 张卡片，包含 {len(audio_files)} 个音频文件")

    # 清理临时文件
    if os.path.exists('temp_cloze'):
        shutil.rmtree('temp_cloze')

if __name__ == "__main__":
    try:
        create_cloze_version()
    except Exception as e:
        print(f"发生错误: {e}")
        import traceback
        traceback.print_exc()
