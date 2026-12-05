from datetime import timedelta
import os
import fcntl
import threading
import gpiod
from gpiod.line import Direction, Bias, Value, Edge

IN = 1
OUT = 0

LOW = 0
HIGH = 1

PUD_DOWN = Bias.PULL_DOWN
PUD_UP = Bias.PULL_UP
PUD_OFF = Bias.DISABLED

RISING = Edge.RISING
FALLING = Edge.FALLING

OUTPUT_DEVICE = "/dev/mygpio_output"
GPIO_CHIP = "/dev/gpiochip0"

MYGPIO_MAGIC = ord("G")
SET_PIN = (MYGPIO_MAGIC << 8) | 0

output_fds = {}
input_requests = {}
input_biases = {}
event_threads = {}

def setup(pin, mode, pull_up_down=PUD_OFF):
    if mode == OUT:
        fd = os.open(OUTPUT_DEVICE, os.O_RDWR)
        fcntl.ioctl(fd, SET_PIN, pin)
        output_fds[pin] = fd

    elif mode == IN:
        settings = gpiod.LineSettings(direction=Direction.INPUT, bias=pull_up_down,
                                      debounce_period=timedelta(milliseconds=10))
        request = gpiod.request_lines(GPIO_CHIP, config={pin: settings})
        input_requests[pin] = request
        input_biases[pin] = pull_up_down
    else:
        raise ValueError("mode must be GPIO.IN or GPIO.OUT")

def input(pin):
    request = input_requests[pin]
    value = request.get_value(pin)
    if value == Value.ACTIVE:
        return HIGH
    else:
        return LOW

def output(pin, value):
    fd = output_fds[pin]
    if value == HIGH:
        os.write(fd, b"1")
    else:
        os.write(fd, b"0")

def _event_loop(pin, callback, stop_event):
    request = input_requests[pin]
    while not stop_event.is_set():
        if request.wait_edge_events(timeout=0.1):
            for event in request.read_edge_events():
                callback(pin)

def add_event_detect(pin, edge, callback, bouncetime=0):
    input_requests[pin].release()
    settings = gpiod.LineSettings(direction=Direction.INPUT, bias=input_biases[pin], edge_detection=edge, debounce_period=timedelta(milliseconds=bouncetime))
    input_requests[pin] = gpiod.request_lines(GPIO_CHIP, config={pin: settings})
    stop_event = threading.Event()
    thread = threading.Thread(target=_event_loop, args=(pin, callback, stop_event), daemon=True)
    event_threads[pin] = (stop_event, thread)
    thread.start()
		
def cleanup():
    for stop_event, thread in event_threads.values():
        stop_event.set()
        thread.join()

    for pin in input_requests:
        input_requests[pin].release()

    for pin in output_fds:
        os.close(output_fds[pin])
    input_requests.clear()
    output_fds.clear()
    input_biases.clear()
    event_threads.clear()

