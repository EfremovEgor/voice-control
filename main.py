from codeop import CommandCompiler
import os
import queue
import sounddevice as sd
from vosk import Model, KaldiRecognizer
import json
import time
from rapidfuzz import process
import socket

HOST = "127.0.0.1"
PORT = 4000

MODEL_PATH = "vosk-model-small-ru-0.22"
SAMPLE_RATE = 16000
WAKE_WORD = "эр два дэ два"
COMMANDS = ["вперед", "привет", "остановись", "лицо", "суета", "стоп"]


GRAMMAR = json.dumps([WAKE_WORD] + COMMANDS + ["[unk]"], ensure_ascii=False)

q = queue.Queue()


def send_data(data):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.connect((HOST, PORT))
        s.sendall(f"{data}\n".encode())


def say(data, message=None):
    def wrapper():
        message = message if message is not None else data
        print(f"[INFO] {message}")

    return wrapper


COMMAND_ACTIONS = {
    "привет": say(1, "привет"),
    "вперед": say(2, "вперед"),
    "остановись": say(3, "остановись"),
    "суета": say(4, "суета"),
    "лицо": say(5, "лицо"),
    "стоп": say(6, "стоп"),
}


def callback(indata, frames, time, status):
    q.put(bytes(indata))


def execute_action(cmd):
    print(f"[INFO] Исполняю команду: {cmd.upper()}")
    COMMAND_ACTIONS[cmd]()


model = Model(MODEL_PATH)
rec = KaldiRecognizer(model, SAMPLE_RATE, GRAMMAR)


def start_listening():
    is_awake = False
    last_act_time = 0
    timeout = 5
    print("--- R2D2 в режиме ожидания (скажите 'Р2Д2') ---")

    with sd.RawInputStream(
        samplerate=SAMPLE_RATE,
        blocksize=8000,
        device=None,
        dtype="int16",
        channels=1,
        callback=callback,
    ):
        while True:
            data = q.get()
            if rec.AcceptWaveform(data):
                result = json.loads(rec.Result())
                text = result.get("text", "")
                if not text:
                    continue

                print(f"DEBUG: {text}")

                if WAKE_WORD in text:
                    if not is_awake:
                        print(">>> Ой! Я проснулся.")
                    is_awake = True
                    last_act_time = time.time()

                    text = text.replace(WAKE_WORD, "").strip()

                if is_awake:
                    if time.time() - last_act_time > timeout:
                        is_awake = False
                        print("<<< Заснул по таймауту.")
                        continue

                    if text:
                        best_match = process.extractOne(text, COMMANDS, score_cutoff=70)
                        found_cmd = best_match[0]

                        if found_cmd:
                            execute_action(found_cmd)
                            is_awake = False
                            print("--- Команда выполнена, сплю ---")
                        else:
                            print(f"Имя услышал, но команду '{text}' не понял...")


if __name__ == "__main__":
    try:
        start_listening()
    except KeyboardInterrupt:
        print("\nВыключение...")
