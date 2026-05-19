import os
import ast

def get_docstring(filepath):
    try:
        with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
            content = f.read()
        tree = ast.parse(content)
        docstring = ast.get_docstring(tree)
        if docstring:
            return docstring.split('\n')[0] # Get first line of docstring
        else:
            # If no docstring, get first few non-empty lines or class/def names
            lines = [l.strip() for l in content.split('\n') if l.strip()]
            for line in lines:
                if line.startswith('def ') or line.startswith('class ') or line.startswith('class_'):
                    return f"Contains definition: {line}"
            return "No docstring or main definition found."
    except Exception as e:
        return f"Error reading file: {str(e)}"

def scan_project(root_dir):
    ignored_dirs = {'.git', '.pytest_cache', '__pycache__', 'node_modules', 'alembic', 'stockai_training.db', 'venv'}
    project_files = []
    for root, dirs, files in os.walk(root_dir):
        dirs[:] = [d for d in dirs if d not in ignored_dirs]
        for file in files:
            ext = os.path.splitext(file)[1].lower()
            if ext in ['.py', '.sh', '.ini', '.ps1', '.yml', '.yaml', '.md']:
                filepath = os.path.join(root, file)
                relpath = os.path.relpath(filepath, root_dir)
                size = os.path.getsize(filepath)
                docstring = ""
                if ext == '.py':
                    docstring = get_docstring(filepath)
                elif ext == '.md':
                    try:
                        with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
                            for line in f:
                                line_stripped = line.strip()
                                if line_stripped.startswith('#'):
                                    docstring = line_stripped.lstrip('#').strip()
                                    break
                    except Exception:
                        pass
                    if not docstring:
                        docstring = "Markdown documentation file."
                
                project_files.append({
                    "path": relpath,
                    "size": size,
                    "type": ext,
                    "desc": docstring
                })
    return project_files


if __name__ == "__main__":
    files = scan_project(r"d:\Stock Market")
    output_path = r"d:\Stock Market\scratch\project_files_analysis.txt"
    with open(output_path, 'w', encoding='utf-8') as out:
        out.write(f"Scanned {len(files)} files in the project.\n\n")
        for f in sorted(files, key=lambda x: x['path']):
            out.write(f"PATH: {f['path']} ({f['size']} bytes)\n")
            if f['desc']:
                out.write(f"  DESC: {f['desc']}\n")
            out.write("\n")
    print(f"Analysis written to {output_path}")
