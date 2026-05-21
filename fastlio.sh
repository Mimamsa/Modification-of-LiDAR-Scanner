#!/usr/bin/env bash

set -Eeuo pipefail


########################################
# Configuration
########################################
readonly SENSOR_IP="169.254.33.211"

readonly STARTUP_DELAY=3
readonly SHUTDOWN_TIMEOUT=5


########################################
# Logging Helper
########################################
log() {
    echo "[$(date '+%F %T')] $*"
}


########################################
# Gracefully terminate a process
# Args:
#   $1 = PID
#   $2 = Process Name
########################################
terminate_process() {
    local pid="$1"
    local name="$2"

    if ! kill -0 "$pid" 2>/dev/null; then
        log "$name already stopped."
        return
    fi

    log "Stopping $name (PID=$pid)..."
    kill "$pid" 2>/dev/null || true

    for ((i=0; i<SHUTDOWN_TIMEOUT; i++)); do
        if ! kill -0 "$pid" 2>/dev/null; then
            log "$name stopped gracefully."
            return
        fi
        sleep 1
    done

    log "$name did not stop in time. Force killing..."
    kill -9 "$pid" 2>/dev/null || true
}


########################################
# Cleanup Routine
########################################
cleanup() {
    log "=== Shutdown sequence initiated ==="

    [[ -n "${ROSBAG_PID:-}" ]] && terminate_process "$ROSBAG_PID" "rosbag"
    [[ -n "${OUSTER_PID:-}" ]] && terminate_process "$OUSTER_PID" "ouster driver"

    log "Shutdown complete."
}


########################################
# Error Handler
########################################
on_error() {
    log "ERROR: Script failed at line $1."
}


########################################
# Wait for topic (readiness function)
########################################
wait_for_topic() {
    local topic="$1"
    local timeout="$2"

    log "Waiting for topic: $topic"

    for ((i=0; i<timeout; i++)); do
        if rostopic list | grep -q "^${topic}$"; then
            log "Topic ready: $topic"
            return 0
        fi

        sleep 1
    done

    log "ERROR: Timeout waiting for topic $topic"
    return 1
}


########################################
# Wait for topic data (readiness function)
########################################
wait_for_topic_data() {
    local topic="$1"
    local timeout="$2"

    log "Waiting for data on $topic"

    timeout "$timeout" rostopic echo -n 1 "$topic" >/dev/null
}


trap 'on_error $LINENO' ERR
trap cleanup EXIT SIGINT SIGTERM


########################################
# Source ROS Environments
########################################
log "Loading ROS environments..."

#source /home/ieclab/thirdParty/ouster_ws/devel/setup.bash
source /home/ieclab/LIO_ws/devel/setup.bash
source /home/ieclab/thirdParty/ouster_ws/devel/setup.bash


########################################
# Start Ouster Driver
########################################
log "Starting Ouster LiDAR driver..."

roslaunch ouster_ros driver.launch \
    sensor_hostname:="$SENSOR_IP" &

OUSTER_PID=$!

sleep "$STARTUP_DELAY"


########################################
# Start Rosbag Recording
########################################
log "Starting rosbag recording..."

rosbag record --tcpnodelay \
    /cloud_registered \
    /path \
    /Odometry \
    /tf \
    /tf_static &

ROSBAG_PID=$!

#sleep "$STARTUP_DELAY"
wait_for_topic "/ouster/points" 15


########################################
# Start Mapping
########################################
log "Starting mapping node..."

#roslaunch sfast_lio mapping_ouster64.launch
roslaunch sfast_lio mapping_ouster128.launch

########################################
# End of Script
########################################
