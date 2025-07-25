#!/bin/bash
# strict_git_collector.sh - Enforces .gitignore rules for all files

output_file="${1:-collected_files.md}"

# Verify Git repository
if ! git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
    echo "Error: Not in a Git repository"
    exit 1
fi

# Create header
{
    echo "# Project Files Documentation"
    echo "Generated on: $(date)"
    echo "Git Revision: $(git rev-parse --short HEAD)"
    echo "Strict .gitignore Enforcement: true"
    echo ""
} > "$output_file"

# Process files with strict .gitignore checks
while IFS= read -r -d '' file; do
    # Skip files matching .gitignore patterns (even tracked ones)
    if git check-ignore -q --no-index "$file"; then
        continue
    fi
    
    # Skip binary files using Git's detection
    if git check-attr -z binary -- "$file" | grep -q 'binary: set'; then
        continue
    fi
    
    # Get file extension
    ext="${file##*.}"
    
    # Add to documentation
    {
        echo "## File: $file"
        echo '```'"$ext"
        cat "$file"
        echo -e "\n"'```'
        echo ""
    } >> "$output_file"
done < <(git ls-files -z --cached --others --exclude-standard)

echo "Collection complete. Output: $output_file"