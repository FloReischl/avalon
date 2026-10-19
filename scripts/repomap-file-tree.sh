#!/bin/bash

python3 -c '''
import re, subprocess

tree_out = subprocess.check_output("cd ~/dev/avalon && git ls-files | tree --fromfile", shell=True, text=True).strip()
with open("/home/flo/dev/avalon/docs/repomap.md", "r") as f:
  content = f.read()

pattern = r"(## File Tree\n\n)(.*?)(?=\n## System)"
new_content = re.sub(pattern, r"\1```\n" + tree_out + r"\n```\n", content, flags=re.DOTALL)

with open("/home/flo/dev/avalon/docs/repomap.md", "w") as f:
  f.write(new_content)
'''
