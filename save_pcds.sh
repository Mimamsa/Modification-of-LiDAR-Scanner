#!/usr/bin/env bash

set -euo pipefail
shopt -s nullglob

# Return the largest numeric suffix among "pcd_*" directories/files.
# Example:
#   pcd_1 pcd_3 pcd_10 -> 10
# If none exists, return 0.
get_latest_pcd_index() {
    local max=0
    local name
    local suffix

    for name in pcd_*; do
        suffix="${name#pcd_}"

        if [[ "$suffix" =~ ^[0-9]+$ ]] && (( suffix > max )); then
            max="$suffix"
        fi
    done

    echo "$max"
}


latest_index=$(get_latest_pcd_index)
next_index=$((latest_index + 1))

# If "pcd" directory exist, rename it to "pcd_[next_index]"
if [[ -d pcd ]]; then
    echo "Existing pcd directory found."
    echo "Archiving to pcd_${next_index}"

    mv pcd "pcd_${next_index}"
fi

# Creating "pcd" directory & cd "pcd"
echo "Creating fresh pcd directory."
mkdir -p pcd
cd pcd

# Save .pcd files from point cloud topic
rosrun pcl_ros pointcloud_to_pcd input:=/cloud_registered _prefix:=map
