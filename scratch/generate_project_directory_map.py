import os
from pathlib import Path

WORKSPACE_DIR = Path("d:/Stock Market").resolve()
ANALYSIS_FILE = WORKSPACE_DIR / "scratch" / "project_files_analysis.txt"
OUTPUT_FILE = WORKSPACE_DIR / "docs" / "PROJECT_DIRECTORY_MAP.md"

def load_analysis_data():
    files_data = []
    current_file = None
    
    with open(ANALYSIS_FILE, 'r', encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if line.startswith("PATH:"):
                # e.g., PATH: market_ai\agents\agents.py (15852 bytes)
                parts = line.split(" ")
                path_part = parts[1]
                size_part = parts[2].replace("(", "") if len(parts) > 2 else "0"
                
                current_file = {
                    "path": path_part.replace("\\", "/"),
                    "size": size_part,
                    "desc": ""
                }
                files_data.append(current_file)
            elif line.startswith("DESC:") and current_file:
                current_file["desc"] = line[5:].strip()
                
    return files_data

def generate_markdown(files_data):
    md = []
    md.append("# StockAI Platform — Project Directory and File Index")
    md.append("\nThis document contains a complete, granular, and fully-mapped index of all files in the **StockAI** repository. Every file listed here is hyperlinked with direct links to the physical workspace for seamless navigation and maintenance.")
    md.append("\n## Table of Contents")
    
    # Categorize files by top-level directories
    categories = {}
    for f in files_data:
        parts = f["path"].split("/")
        if len(parts) == 1:
            cat = "Root Directory"
        else:
            cat = parts[0]
            if cat == "market_ai" and len(parts) > 2:
                cat = f"market_ai/{parts[1]}"
            elif cat == "services" and len(parts) > 2:
                cat = f"services/{parts[1]}"
            elif cat == "tests" and len(parts) > 2:
                cat = f"tests/{parts[1]}"
        
        if cat not in categories:
            categories[cat] = []
        categories[cat].append(f)
        
    for cat in sorted(categories.keys()):
        anchor = cat.lower().replace(" ", "-").replace("/", "")
        md.append(f"- [{cat}](#{anchor})")
        
    md.append("\n---")
    
    for cat in sorted(categories.keys()):
        anchor = cat.lower().replace(" ", "-").replace("/", "")
        md.append(f"\n## {cat}")
        md.append("\n| File Path | Size (Bytes) | Description & Role in Architecture |")
        md.append("| :--- | :--- | :--- |")
        
        for f in sorted(categories[cat], key=lambda x: x["path"]):
            filename = f["path"].split("/")[-1]
            # Replace spaces in path for markdown link
            url_path = f["path"].replace(" ", "%20")
            link = f"[{filename}](file:///d:/Stock%20Market/{url_path})"
            
            # Escape pipes in desc
            desc = f["desc"].replace("|", "\\|") if f["desc"] else "No specific description available."
            md.append(f"| {link}<br>`{f['path']}` | {f['size']} | {desc} |")
            
    return "\n".join(md)

if __name__ == "__main__":
    if not ANALYSIS_FILE.exists():
        print(f"Error: {ANALYSIS_FILE} not found. Please run the analysis script first.")
        exit(1)
        
    print("Loading analysis data...")
    files_data = load_analysis_data()
    print(f"Loaded {len(files_data)} files details.")
    
    print("Generating markdown...")
    markdown_content = generate_markdown(files_data)
    
    print(f"Writing to {OUTPUT_FILE}...")
    with open(OUTPUT_FILE, 'w', encoding='utf-8') as out:
        out.write(markdown_content)
        
    print("Success!")
