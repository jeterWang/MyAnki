import sqlite3
import json
import zipfile
import os
import genanki
from datetime import datetime

def analyze_apkg(apkg_path):
    """分析apkg文件结构"""
    print(f"正在分析 {apkg_path}...")

    # 解压apkg文件
    with zipfile.ZipFile(apkg_path, 'r') as zip_ref:
        zip_ref.extractall('temp_extract')

    # 读取数据库
    conn = sqlite3.connect('temp_extract/collection.anki2')
    cursor = conn.cursor()

    # 获取表结构
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
    tables = cursor.fetchall()
    print("数据库表：", tables)

    # 获取卡片模板
    cursor.execute("SELECT models FROM col")
    models_data = cursor.fetchone()[0]
    models = json.loads(models_data)

    print("\n卡片模板：")
    for model_id, model in models.items():
        print(f"模板ID: {model_id}")
        print(f"名称: {model['name']}")
        print(f"字段数量: {len(model['flds'])}")
        print(f"模板数量: {len(model['tmpls'])}")
        print("-" * 50)

    # 获取笔记数量
    cursor.execute("SELECT COUNT(*) FROM notes")
    note_count = cursor.fetchone()[0]
    print(f"总笔记数: {note_count}")

    # 获取一些笔记示例（限制数量以避免编码问题）
    cursor.execute("SELECT id, flds FROM notes LIMIT 3")
    notes = cursor.fetchall()

    print("\n笔记示例（ID和字段数量）:")
    for note in notes:
        fields = note[1].split('\x1f')
        print(f"ID: {note[0]}, 字段数: {len(fields)}")
        print("-" * 30)

    conn.close()
    return models, notes

def create_fill_in_blank_model(original_model):
    """创建填空题模型"""
    model_id = original_model['id'] + 1000000000  # 创建新的模型ID

    # 创建填空题模型
    fill_in_blank_model = genanki.Model(
        model_id,
        f"{original_model['name']} - 填空版",
        fields=[
            {'name': 'Front'},
            {'name': 'Back'}
        ],
        templates=[
            {
                'name': '填空题',
                'qfmt': '''
<div style="font-size: 20px; text-align: center; margin: 20px;">
{{Front}}
</div>
<hr>
<div style="margin-top: 30px;">
请输入英文单词：
</div>
''',
                'afmt': '''
<div style="font-size: 20px; text-align: center; margin: 20px;">
{{Front}}
</div>
<hr>
<div style="margin-top: 30px;">
{{type:Back}}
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

def convert_to_fill_in_blank(apkg_path, output_path):
    """将TOEFL词汇文件转换为填空题格式"""
    print(f"开始转换 {apkg_path} 为填空题格式...")

    # 分析原始文件
    models, sample_notes = analyze_apkg(apkg_path)

    # 重新获取所有笔记
    with zipfile.ZipFile(apkg_path, 'r') as zip_ref:
        zip_ref.extractall('temp_extract')

    conn = sqlite3.connect('temp_extract/collection.anki2')
    cursor = conn.cursor()
    cursor.execute("SELECT id, flds FROM notes")
    all_notes = cursor.fetchall()
    conn.close()

    # 创建新的牌组
    deck_id = int(datetime.now().timestamp())
    deck = genanki.Deck(deck_id, "TOEFL - 填空版")

    # 选择第一个模型进行转换
    original_model = list(models.values())[0]
    fill_in_model = create_fill_in_blank_model(original_model)

    # 获取字段名
    field_names = [field['name'] for field in original_model['flds']]
    print(f"字段名: {field_names}")

    # 处理笔记
    converted_count = 0
    for note in all_notes:
        # 解析笔记字段
        fields_data = note[1].split('\x1f')  # 字段数据在第2个位置

        if len(fields_data) >= 4:  # 至少有word, pos, definition, example_en
            word = fields_data[0].strip()
            pos = fields_data[1].strip()
            definition = fields_data[3].strip()
            example_en = fields_data[4].strip()

            # 跳过空的单词
            if not word:
                continue

            # 创建填空题格式的问题
            # 使用定义或例句作为提示，让用户输入单词
            if definition:
                question = f"根据定义填写单词：\n{definition}"
            elif example_en:
                # 在例句中挖空
                if word.lower() in example_en.lower():
                    # 尝试在例句中找到单词位置并替换
                    question = f"请填写句子中缺少的单词：\n{example_en.replace(word, '_____')}"
                else:
                    question = f"请根据例句填写单词：\n{example_en}"
            else:
                question = f"请填写单词："

            # 添加词性提示
            if pos:
                question += f"\n\n词性：{pos}"

            # 创建新笔记
            my_note = genanki.Note(
                model=fill_in_model,
                fields=[question, word]
            )

            deck.add_note(my_note)
            converted_count += 1

            if converted_count % 100 == 0:
                print(f"已转换 {converted_count} 个单词...")

    # 生成新的apkg文件
    package = genanki.Package(deck)
    package.write_to_file(output_path)

    print(f"转换完成！新文件保存为: {output_path}")
    print(f"共转换了 {converted_count} 张卡片")

def clean_question_text(text):
    """清理问题文本，去掉选择题选项"""
    # 移除常见的选择题格式
    lines = text.split('\n')
    cleaned_lines = []

    for line in lines:
        line = line.strip()
        # 如果是选项行（A. B. C. D.开头），跳过
        if line and not (line[0] in ['A', 'B', 'C', 'D'] and len(line) > 1 and line[1] in ['.', ')', '、']):
            cleaned_lines.append(line)

    return '\n'.join(cleaned_lines)

def cleanup():
    """清理临时文件"""
    import shutil
    if os.path.exists('temp_extract'):
        shutil.rmtree('temp_extract')

if __name__ == "__main__":
    try:
        # 清理之前的临时文件
        cleanup()

        # 转换为填空题格式
        convert_to_fill_in_blank("../TOEFL__.apkg", "../TOEFL_fill_in_blank.apkg")

    except Exception as e:
        print(f"发生错误: {e}")
        import traceback
        traceback.print_exc()
    finally:
        cleanup()