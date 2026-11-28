import os
import sys

def search_files_in_directory(search_text, case_sensitive=False):
    """
    在当前目录及子目录下搜索包含指定文本的文件
    
    :param search_text: 要搜索的文本字符串
    :param case_sensitive: 是否区分大小写，默认为 False (不区分)
    """
    current_dir = os.getcwd()
    found_files = []
    
    print(f"正在当前目录 '{current_dir}' 下搜索文本: '{search_text}' ...")
    print("-" * 50)

    for root, dirs, files in os.walk(current_dir):
        # 可选：如果想忽略隐藏文件夹或特定文件夹（如 .git, __pycache__），可以修改 dirs
        # dirs[:] = [d for d in dirs if not d.startswith('.')]
        
        for filename in files:
            file_path = os.path.join(root, filename)
            
            # 获取相对路径，使输出更整洁
            relative_path = os.path.relpath(file_path, current_dir)
            
            try:
                # 尝试以 utf-8 编码读取文件
                # errors='ignore' 会跳过无法解码的字符，防止二进制文件导致报错
                with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                    content = f.read()
                    
                    if case_sensitive:
                        if search_text in content:
                            found_files.append(relative_path)
                    else:
                        if search_text.lower() in content.lower():
                            found_files.append(relative_path)
                            
            except PermissionError:
                # 跳过没有权限读取的文件
                continue
            except Exception as e:
                # 跳过其他读取错误（如某些特殊的系统文件）
                continue

    if found_files:
        print(f"\n找到 {len(found_files)} 个匹配的文件:")
        for file in found_files:
            print(f" - {file}")
    else:
        print("\n未找到包含该文本的文件。")

def main():
    print("=== 文件内容搜索工具 ===")
    
    # 获取用户输入
    search_text = input("请输入要搜索的文本: ").strip()
    
    if not search_text:
        print("错误：搜索文本不能为空。")
        return

    # 询问是否区分大小写
    case_input = input("是否区分大小写? (y/n, 默认 n): ").strip().lower()
    case_sensitive = True if case_input == 'y' else False

    print() # 换行
    search_files_in_directory(search_text, case_sensitive)

if __name__ == "__main__":
    main()
