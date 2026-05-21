#!/usr/bin/env python3
import os
import select
import time
import subprocess
import signal
import threading
import queue


BUTTON_PIN = "1106"

GPIO_PATH = "/sys/class/gpio/gpio{}"
RED_LED = "/sys/class/leds/red/brightness"
GREEN_LED = "/sys/class/leds/green/brightness"
BLUE_LED = "/sys/class/leds/blue/brightness"


def write(path, value):
    with open(path, "w") as f:
        f.write(str(value))


def gpio_file(pin, name):
    return f"{GPIO_PATH.format(pin)}/{name}"


def setup_gpio(pin):
    if not os.path.exists(GPIO_PATH.format(pin)):
        write("/sys/class/gpio/export", pin)
        time.sleep(0.1)

    write(gpio_file(pin, "direction"), "in")
    write(gpio_file(pin, "edge"), "both")


class LEDController:
    """
    Production-grade async LED controller.
    Thread-safe / Non-blocking / Queue-based / State-machine capable.
    """

    MODE_OFF = "off"
    MODE_ON = "on"
    MODE_IDLE = "idle"
    MODE_BUSY = "busy"
    #MODE_ERROR = "error"
    #MODE_SUCCESS = "success"
    MODE_HEARTBEAT = "heartbeat"
    MODE_BREATH = "breath"

    def __init__(self, led_name="red"):
        self.base = f"/sys/class/leds/{led_name}"

        self.trigger = f"{self.base}/trigger"
        self.brightness = f"{self.base}/brightness"
        self.delay_on = f"{self.base}/delay_on"
        self.delay_off = f"{self.base}/delay_off"
        self.breath = f"{self.base}/breath"

        self._lock = threading.Lock()
        self._queue = queue.Queue()

        self._persistent_mode = self.MODE_OFF
        self._running = True

        self._worker = threading.Thread(
            target=self._worker_loop,
            daemon=True
        )
        self._worker.start()

    ########################################################
    # Low-level sysfs write
    ########################################################

    def _write(self, path, value):
        with open(path, "w") as f:
            f.write(str(value))

    ########################################################
    # Hardware control primitives
    ########################################################

    def _apply_mode(self, mode):
        if mode == self.MODE_OFF:
            self._write(self.brightness, 0)

        elif mode == self.MODE_ON:
            self._write(self.brightness, 255)

        elif mode == self.MODE_IDLE:
            self._write(self.trigger, "timer")
            self._write(self.delay_on, 1000)
            self._write(self.delay_off, 1000)

        elif mode == self.MODE_BUSY:
            self._write(self.trigger, "timer")
            self._write(self.delay_on, 300)
            self._write(self.delay_off, 300)

        #elif mode == self.MODE_ERROR:
        #    self._write(self.trigger, "timer")
        #    self._write(self.delay_on, 100)
        #    self._write(self.delay_off, 100)

        #elif mode == self.MODE_SUCCESS:
        #    self._write(self.trigger, "timer")
        #    self._write(self.delay_on, 50)
        #    self._write(self.delay_off, 1000)

        elif mode == self.MODE_HEARTBEAT:
            self._write(self.trigger, "timer")
            self._write(self.delay_on, 50)
            self._write(self.delay_off, 50)

        elif mode == self.MODE_BREATH:
            self._write(self.breath, 1)

        else:
            raise ValueError(f"Unknown LED mode: {mode}")

    ########################################################
    # Worker thread
    ########################################################

    def _worker_loop(self):
        while self._running:
            try:
                task = self._queue.get(timeout=0.1)

                if task["type"] == "persistent":
                    with self._lock:
                        self._persistent_mode = task["mode"]
                        self._apply_mode(task["mode"])

                elif task["type"] == "temporary":
                    with self._lock:
                        self._apply_mode(task["mode"])

                    time.sleep(task["duration"])

                    with self._lock:
                        self._apply_mode(self._persistent_mode)

            except queue.Empty:
                continue

    ########################################################
    # Public API
    ########################################################

    def set_mode(self, mode):
        """
        Set persistent LED mode.
        """
        self._queue.put({
            "type": "persistent",
            "mode": mode
        })

    def flash(self, mode, duration=2):
        """
        Temporarily override LED mode.
        """
        self._queue.put({
            "type": "temporary",
            "mode": mode,
            "duration": duration
        })

    ########################################################
    # Cleanup
    ########################################################

    def stop(self):
        self._running = False
        self._worker.join()

        self._apply_mode(self.MODE_OFF)


def main():

    led_red = LEDController(led_name='red')  # indicates poll status

    setup_gpio(BUTTON_PIN)

    fd = os.open(
        gpio_file(BUTTON_PIN, "value"),
        os.O_RDONLY | os.O_NONBLOCK
    )

    poller = select.poll()
    poller.register(fd, select.POLLPRI)

    # Initial read (clear interrupt)
    os.read(fd, 1)

    process = None

    print("Waiting button...")
    led_red.set_mode("on")

    try:
        while True:
            poller.poll()

            os.lseek(fd, 0, os.SEEK_SET)
            value = os.read(fd, 1).decode()

            if value != '1':
                continue

            if process is None:
                process = subprocess.Popen(
                    ["/home/ieclab/csc/fastlio.sh"],
                    preexec_fn=os.setsid
                )
                #process = subprocess.Popen(
                #    ["tmux", "new", "-d", "-s", "fastlio",
                #     "\'/home/ieclab/csc/fastlio.sh\'"],
                #)
                led_red.set_mode("breath")
                print("Process started.")

            else:
                #process.send_signal(signal.SIGINT)
                os.killpg(
                    os.getpgid(process.pid),
                    signal.SIGINT
                )
                process.wait()
                #process = subprocess.Popen(
                #        ["tmux", "send-keys", "-t", "fastlio", "C-c"],
                #)

                process = None
                led_red.set_mode("on")
                print("Process stopped.")

            time.sleep(1)
    except Exception as e:
        print(e)
    finally:
        os.close(fd)
        led_red.set_mode("off")


if __name__ == "__main__":
    main()
