#!/usr/bin/env bash
# Fixes ownership and requeue but still locks the data file, which every save replaces.
bash "$(dirname "$0")/good.sh" "$1" && sed -i 's/self.path + ".lock"/self.path/' "$1/jobqueue/queue.py"
