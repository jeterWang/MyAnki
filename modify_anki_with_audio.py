import sqlite3
import json
import zipfile
import os
import genanki
import shutil
from datetime import datetime

def create_fill_in_blank_model_with_audio():
    """创建带音频的填空题模型"""
    model_id = 1556532380136 + 2000000000  # 新的模型ID

    # 创建带音频的填空题模型
    fill_in_blank_model = genanki.Model(
        model_id,
        "TOEFL - 填空版(带音频)",
        fields=[
            {'name': 'Question'},
            {'name': 'Answer'},
            {'name': 'Audio'}
        ],
        templates=[
            {
                'name': '填空题',
                'qfmt': '''
<div style="font-size: 20px; text-align: center; margin: 20px;">
{{Audio}}
<div style="margin: 20px 0;">
{{Question}}
</div>
<hr>
<div style="margin-top: 30px;">
请输入英文单词：
</div>
''',
                'afmt': '''
<div style="font-size: 20px; text-align: center; margin: 20px;">
{{Audio}}
<div style="margin: 20px 0;">
{{Question}}
</div>
<hr>
<div style="margin-top: 30px;">
{{type:Answer}}
</div>
'''
            }
        ],
        css='''
.card {
  font-family: Arial, sans-serif;
  font-size: 20px;
  text-align: center;
  color: black;
  background-color: white;
}

.typeGood {
  background-color: #a5d6a7;
}

.typeBad {
  background-color: #ef9a9a;
}

.typeMissed {
  background-color: #fff59d;
}
'''
    )

    return fill_in_blank_model

def convert_to_fill_in_blank_with_audio(apkg_path, output_path):
    """将TOEFL词汇文件转换为带音频的填空题格式"""
    print(f"开始转换 {apkg_path} 为带音频的填空题格式...")

    # 首先读取媒体映射
    media_mapping = {}
    try:
        with zipfile.ZipFile(apkg_path, 'r') as zip_ref:
            if 'media' in zip_ref.namelist():
                with zip_ref.open('media') as media_file:
                    media_data = json.loads(media_file.read().decode('utf-8'))
                    media_mapping = {int(k): v for k, v in media_data.items()}
                    print(f"加载了 {len(media_mapping)} 个媒体文件映射")
    except Exception as e:
        print(f"读取媒体映射失败: {e}")

    # 解压原始文件
    with zipfile.ZipFile(apkg_path, 'r') as zip_ref:
        zip_ref.extractall('temp_extract')

    # 读取数据库
    conn = sqlite3.connect('temp_extract/collection.anki2')
    cursor = conn.cursor()

    # 获取卡片模板信息
    cursor.execute("SELECT models FROM col")
    models_data = cursor.fetchone()[0]
    models = json.loads(models_data)

    # 获取所有笔记
    cursor.execute("SELECT id, flds FROM notes")
    all_notes = cursor.fetchall()
    conn.close()

    print(f"找到 {len(all_notes)} 个单词")

    # 创建新的牌组
    deck_id = int(datetime.now().timestamp())
    deck = genanki.Deck(deck_id, "TOEFL - 填空版(带音频)")

    fill_in_model = create_fill_in_blank_model_with_audio()

    # 获取字段名
    original_model = list(models.values())[0]
    field_names = [field['name'] for field in original_model['flds']]
    print(f"字段名: {field_names}")

    # 处理笔记
    converted_count = 0
    media_files = {}

    for note in all_notes:
        # 解析笔记字段
        fields_data = note[1].split('\x1f')

        if len(fields_data) >= 4:
            word = fields_data[0].strip()
            pos = fields_data[1].strip()
            audio_ref = fields_data[2].strip() if len(fields_data) > 2 else ""
            definition = fields_data[3].strip()
            example_en = fields_data[4].strip()

            # 跳过空的单词
            if not word:
                continue

            # 创建填空题格式的问题
            if definition:
                question = f"根据定义填写单词：\n{definition}"
            elif example_en:
                if word.lower() in example_en.lower():
                    question = f"请填写句子中缺少的单词：\n{example_en.replace(word, '_____')}"
                else:
                    question = f"请根据例句填写单词：\n{example_en}"
            else:
                question = f"请填写单词："

            # 添加词性提示
            if pos:
                question += f"\n\n词性：{pos}"

            # 处理音频文件
            audio_field = ""
            if audio_ref:
                # 解析音频引用格式 [sound:数字编号]
                if audio_ref.startswith('[sound:') and audio_ref.endswith(']'):
                    try:
                        audio_id = int(audio_ref[7:-1])  # 提取数字ID

                        # 查找对应的音频文件名
                        if audio_id in media_mapping:
                            filename = media_mapping[audio_id]

                            # 复制音频文件到临时目录
                            temp_audio_path = f"temp_media/{filename}"
                            os.makedirs("temp_media", exist_ok=True)

                            # 从原始zip文件中提取音频
                            with zipfile.ZipFile(apkg_path, 'r') as zip_ref:
                                if str(audio_id) in zip_ref.namelist():
                                    with zip_ref.open(str(audio_id)) as source, open(temp_audio_path, 'wb') as target:
                                        shutil.copyfileobj(source, target)

                                    # 生成新的音频引用
                                    new_audio_ref = f"[sound:{filename}]"
                                    audio_field = new_audio_ref

                                    if converted_count % 100 == 0:
                                        print(f"已转换 {converted_count} 个单词，包含音频: {filename}")
                    except (ValueError, KeyError) as e:
                        pass  # 忽略无效的音频引用

            # 创建新笔记
            my_note = genanki.Note(
                model=fill_in_model,
                fields=[question, word, audio_field]
            )

            deck.add_note(my_note)
            converted_count += 1

            if converted_count % 100 == 0:
                print(f"已转换 {converted_count} 个单词...")

    # 生成新的apkg文件，包含媒体文件
    package = genanki.Package(deck)

    # 添加媒体文件
    if os.path.exists("temp_media"):
        media_files_list = []
        for filename in os.listdir("temp_media"):
            media_files_list.append(f"temp_media/{filename}")

        if media_files_list:
            print(f"添加 {len(media_files_list)} 个媒体文件...")
            package.media_files = media_files_list

    package.write_to_file(output_path)

    print(f"转换完成！新文件保存为: {output_path}")
    print(f"共转换了 {converted_count} 张卡片")
    if os.path.exists("temp_media"):
        print(f"包含 {len(os.listdir('temp_media'))} 个音频文件")

def cleanup():
    """清理临时文件"""
    import shutil
    if os.path.exists('temp_extract'):
        shutil.rmtree('temp_extract')
    if os.path.exists('temp_media'):
        shutil.rmtree('temp_media')

if __name__ == "__main__":
    try:
        # 清理之前的临时文件
        cleanup()

        # 转换为带音频的填空题格式
        convert_to_fill_in_blank_with_audio("../TOEFL__.apkg", "../TOEFL_fill_in_blank_with_audio.apkg")

    except Exception as e:
        print(f"发生错误: {e}")
        import traceback
        traceback.print_exc()
    finally:
        cleanup()