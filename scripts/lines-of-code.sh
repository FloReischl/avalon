cd ~/dev/avalon

git ls-files -z -- '*.py' '*.ts' '*.tsx' '*.vue' '*.rs' '*.yaml' '*.sh' '*.json' '*.rs' '*.md' | xargs -0 wc -l
