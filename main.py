import os
import queue
import sounddevice as sd
from vosk import Model, KaldiRecognizer
import json
import time
from rapidfuzz import process

MODEL_PATH = "vosk-model-small-ru-0.22"
SAMPLE_RATE = 16000
WAKE_WORD = "эр два дэ два"
COMMANDS = ["вперед", "назад", "привет", "пока", "стоп", "проверка"]

GRAMMAR = json.dumps([WAKE_WORD] + COMMANDS + ["[unk]"], ensure_ascii=False)

q = queue.Queue()


def callback(indata, frames, time, status):
    q.put(bytes(indata))


def execute_action(cmd):
    print(f"!!! ИСПОЛНЯЮ КОМАНДУ: {cmd.upper()} !!!")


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

                # 1. ПРОВЕРКА АКТИВАЦИИ (Просыпаемся, если услышали имя)
                if WAKE_WORD in text:
                    if not is_awake:
                        print(">>> Ой! Я проснулся.")
                        # play_beep_sound() # Робот дает знак, что слушает
                    is_awake = True
                    last_act_time = time.time()

                    # Удаляем имя из текста, чтобы искать только команду
                    # (например, "эр два дэ два вперед" -> "вперед")
                    text = text.replace(WAKE_WORD, "").strip()

                # 2. ОБРАБОТКА КОМАНДЫ
                if is_awake:
                    # Если время вышло — засыпаем
                    if time.time() - last_act_time > timeout:
                        is_awake = False
                        print("<<< Заснул по таймауту.")
                        continue

                    # Если после удаления имени что-то осталось (слитная фраза)
                    # или если мы уже были в режиме ожидания (раздельная фраза)
                    if text:
                        best_match = process.extractOne(text, COMMANDS, score_cutoff=70)
                        found_cmd = best_match[0]

                        if found_cmd:
                            execute_action(found_cmd)
                            # После команды можно либо уснуть, либо продлить ожидание
                            is_awake = False
                            print("--- Команда выполнена, сплю ---")
                        else:
                            print(f"Имя услышал, но команду '{text}' не понял...")


if __name__ == "__main__":
    try:
        start_listening()
    except KeyboardInterrupt:
        print("\nВыключение...")
