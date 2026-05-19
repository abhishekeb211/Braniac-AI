import os
import re
from pathlib import Path

# Workspace path
WORKSPACE_DIR = Path("d:/Stock Market").resolve()
DOCS_DIR = WORKSPACE_DIR / "docs"
README_PATH = WORKSPACE_DIR / "README.md"

# List of files to ignore for indexing
IGNORE_DIRS = {'.git', '.pytest_cache', '__pycache__', '.venv', '.gemini', 'node_modules', '.supper-ide'}
IGNORE_FILES = {'__init__.py'}

# Virtual to Physical mapping for consolidated files
VIRTUAL_TO_PHYSICAL_MAPPING = {
    "tests/unit/test_phase_26.py": "tests/unit/test_phase_26_27.py",
    "tests/unit/test_phase_27.py": "tests/unit/test_phase_26_27.py",
    "tests/unit/test_phase_28.py": "tests/unit/test_phase_28_29.py",
    "tests/unit/test_phase_29.py": "tests/unit/test_phase_28_29.py",
    "tests/unit/test_phase_30.py": "tests/unit/test_setup_backtester.py",
    "tests/unit/test_phase_31.py": "tests/unit/test_setup_backtester.py",
    "tests/unit/test_phase_32.py": "tests/unit/test_setup_backtester.py",
    "tests/unit/test_phase_34.py": "tests/unit/test_phase_34_36.py",
    "tests/unit/test_phase_35.py": "tests/unit/test_phase_34_36.py",
    "tests/unit/test_phase_36.py": "tests/unit/test_phase_34_36.py",
    "tests/unit/test_phase_37.py": "tests/unit/test_phase_37_38.py",
    "tests/unit/test_phase_38.py": "tests/unit/test_phase_37_38.py",
    "tests/unit/test_phase_39.py": "tests/unit/test_phase_39_40.py",
    "tests/unit/test_phase_40.py": "tests/unit/test_phase_39_40.py",
    
    "test_phase_26.py": "tests/unit/test_phase_26_27.py",
    "test_phase_27.py": "tests/unit/test_phase_26_27.py",
    "test_phase_28.py": "tests/unit/test_phase_28_29.py",
    "test_phase_29.py": "tests/unit/test_phase_28_29.py",
    "test_phase_30.py": "tests/unit/test_setup_backtester.py",
    "test_phase_31.py": "tests/unit/test_setup_backtester.py",
    "test_phase_32.py": "tests/unit/test_setup_backtester.py",
    "test_phase_34.py": "tests/unit/test_phase_34_36.py",
    "test_phase_35.py": "tests/unit/test_phase_34_36.py",
    "test_phase_36.py": "tests/unit/test_phase_34_36.py",
    "test_phase_37.py": "tests/unit/test_phase_37_38.py",
    "test_phase_38.py": "tests/unit/test_phase_37_38.py",
    "test_phase_39.py": "tests/unit/test_phase_39_40.py",
    "test_phase_40.py": "tests/unit/test_phase_39_40.py",
}

def build_project_file_index():
    relative_paths = []
    basename_to_relative = {}
    
    for root, dirs, files in os.walk(WORKSPACE_DIR):
        dirs[:] = [d for d in dirs if d not in IGNORE_DIRS]
        
        for file in files:
            if file in IGNORE_FILES:
                continue
                
            full_path = Path(root) / file
            rel_path = full_path.relative_to(WORKSPACE_DIR).as_posix()
            
            relative_paths.append(rel_path)
            
            if file not in basename_to_relative:
                basename_to_relative[file] = rel_path
            else:
                existing_path = basename_to_relative[file]
                if 'scratch' in existing_path and 'scratch' not in rel_path:
                    basename_to_relative[file] = rel_path
                    
    # Add virtual relative paths and basenames to our index, so they are searched for
    for virtual_ref in VIRTUAL_TO_PHYSICAL_MAPPING:
        if virtual_ref not in relative_paths and '/' in virtual_ref:
            relative_paths.append(virtual_ref)
            
    relative_paths.sort(key=len, reverse=True)
    return relative_paths, basename_to_relative

def unnest_links(text):
    pattern = re.compile(r'\[+([^\[\]]+)\]+\((file:///[^\)]+)\)(?:\]\((file:///[^\)]+)\))*')
    return pattern.sub(r'[\1](\2)', text)

def apply_aliases_to_text(text, relative_paths, basename_to_relative, filename_context=""):
    # First, un-nest any previously messed up links
    text = unnest_links(text)
    
    pattern_code_block = re.compile(r'(```[\s\S]*?```)')
    parts = pattern_code_block.split(text)
    
    new_links = {}
    new_link_counter = 0
    
    for i in range(len(parts)):
        if parts[i].startswith('```'):
            continue
            
        block = parts[i]
        
        # 1. Extract existing markdown links (to protect them from any further replacements)
        existing_links = []
        def existing_link_replacer(match):
            existing_links.append(match.group(0))
            return f"__EXISTING_LINK_PLACEHOLDER_{len(existing_links)-1}__"
            
        block = re.sub(r'\[[^\]]*\]\([^\)]*\)', existing_link_replacer, block)
        
        # Helper to get physical target path
        def get_target_path(content):
            if content in VIRTUAL_TO_PHYSICAL_MAPPING:
                return VIRTUAL_TO_PHYSICAL_MAPPING[content]
            if content in relative_paths:
                return content
            if content in basename_to_relative:
                return basename_to_relative[content]
            return None
            
        # 2. Match inline code file references: `file` or `path/to/file`
        def inline_code_replacer(match):
            nonlocal new_link_counter
            content = match.group(1).strip()
            target_rel_path = get_target_path(content)
                
            if target_rel_path:
                url_path = target_rel_path.replace(" ", "%20")
                placeholder = f"__NEW_LINK_PLACEHOLDER_{new_link_counter}__"
                new_links[placeholder] = f"[{content}](file:///d:/Stock%20Market/{url_path})"
                new_link_counter += 1
                print(f"[{filename_context}] Inline code link: `{content}` -> {target_rel_path}")
                return placeholder
                
            return match.group(0)
            
        block = re.sub(r'`([^`\n]+)`', inline_code_replacer, block)
        
        # 3. Match relative paths in plain text (longest first)
        for rel_path in relative_paths:
            escaped_path = re.escape(rel_path)
            pattern = re.compile(r'(?<![a-zA-Z0-9_\-\/])' + escaped_path + r'(?![a-zA-Z0-9_\-\.\/])')
            
            target_rel_path = get_target_path(rel_path)
            if not target_rel_path:
                continue
                
            def path_replacer(match):
                nonlocal new_link_counter
                url_path = target_rel_path.replace(" ", "%20")
                placeholder = f"__NEW_LINK_PLACEHOLDER_{new_link_counter}__"
                new_links[placeholder] = f"[{rel_path}](file:///d:/Stock%20Market/{url_path})"
                new_link_counter += 1
                print(f"[{filename_context}] Path link: {rel_path} -> {target_rel_path}")
                return placeholder
                
            block = pattern.sub(path_replacer, block)
            
        # 4. Match file basenames in plain text
        # List of all basenames, including virtual ones
        all_basenames = list(basename_to_relative.keys()) + [k for k in VIRTUAL_TO_PHYSICAL_MAPPING if '/' not in k]
        # Remove duplicates
        all_basenames = sorted(list(set(all_basenames)), key=len, reverse=True)
        
        for basename in all_basenames:
            if '.' not in basename:
                continue
            escaped_basename = re.escape(basename)
            pattern = re.compile(r'(?<![a-zA-Z0-9_\-\/])' + escaped_basename + r'(?![a-zA-Z0-9_\-\.\/])')
            
            target_rel_path = get_target_path(basename)
            if not target_rel_path:
                continue
                
            def base_replacer(match):
                nonlocal new_link_counter
                url_path = target_rel_path.replace(" ", "%20")
                placeholder = f"__NEW_LINK_PLACEHOLDER_{new_link_counter}__"
                new_links[placeholder] = f"[{basename}](file:///d:/Stock%20Market/{url_path})"
                new_link_counter += 1
                print(f"[{filename_context}] Basename link: {basename} -> {target_rel_path}")
                return placeholder
                
            block = pattern.sub(base_replacer, block)
            
        # 5. Restore new links placeholders
        for placeholder, link_markdown in new_links.items():
            block = block.replace(placeholder, link_markdown)
            
        # 6. Restore existing links placeholders
        for idx, original_link in enumerate(existing_links):
            block = block.replace(f"__EXISTING_LINK_PLACEHOLDER_{idx}__", original_link)
            
        parts[i] = block
        
    return "".join(parts)

def main():
    print("Building project file index (with virtual test files mapping)...")
    relative_paths, basename_to_relative = build_project_file_index()
    print(f"Indexed {len(relative_paths)} project files & fallbacks.")
    
    # Find all .md files in docs/ and the root README.md
    md_files = []
    if DOCS_DIR.exists():
        for root, _, files in os.walk(DOCS_DIR):
            for file in files:
                if file.endswith('.md'):
                    md_files.append(Path(root) / file)
                    
    if README_PATH.exists():
        md_files.append(README_PATH)
        
    print(f"Found {len(md_files)} markdown files to process.")
    
    updated_count = 0
    for md_path in md_files:
        rel_md_path = md_path.relative_to(WORKSPACE_DIR).as_posix()
        try:
            with open(md_path, 'r', encoding='utf-8') as f:
                content = f.read()
                
            updated_content = apply_aliases_to_text(content, relative_paths, basename_to_relative, rel_md_path)
            
            if content != updated_content:
                with open(md_path, 'w', encoding='utf-8') as f:
                    f.write(updated_content)
                print(f"==> Updated: {rel_md_path}\n")
                updated_count += 1
            else:
                pass
        except Exception as e:
            print(f"Error processing {md_path}: {e}")
            
    print(f"Done! Cleaned and correctly linked {updated_count} out of {len(md_files)} files.")

if __name__ == "__main__":
    main()
