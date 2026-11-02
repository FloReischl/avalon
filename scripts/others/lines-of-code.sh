#!/bin/bash

cd ~/dev/avalon

git ls-files | xargs wc -l | tail -n 1