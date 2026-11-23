"""ARIA - Wake word detection usando Vosk (offline, barato, en proceso)."""
import os
import queue
import threading
import time
from typing import Callable, List, Optional

import vosk


class WakeWordDetector:
    """Detecta palabras de activación (wake words) usando Vosk en streaming."""

    # Palabras de activación configurables
    DEFAULT_WAKE_WORDS = [
        "aria", "hola aria", "oye aria", "despierta aria",
        "prendete aria", "enciende aria", "hey aria", "ok aria"
    ]

    def __init__(
        self,
        model_path: str,
        wake_words: Optional[List[str]] = None,
        on_detected: Optional[Callable[[str], None]] = None,
        sample_rate: int = 16000,
        chunk_size: int = 4000,
    ):
        self.model_path = model_path
        self.wake_words = [w.lower() for w in (wake_words or self.DEFAULT_WAKE_WORDS)]
        self.on_detected = on_detected
        self.sample_rate = sample_rate
        self.chunk_size = chunk_size

        self._model = None
        self._rec = None
        self._audio_queue: queue.Queue = queue.Queue()
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._stream = None
        self._last_detection = 0
        self._cooldown = 3.0  # segundos entre detecciones

    def _load_model(self):
        if self._model is None:
            self._model = vosk.Model(self.model_path)
        return self._model

    def _audio_callback(self, indata, frames, time_info, status):
        """Callback de entrada de audio (sounddevice)."""
        if status:
            pass  # silencioso
        self._audio_queue.put(bytes(indata))

    def start(self) -> bool:
        """Inicia la detección en un hilo separado."""
        if self._running:
            return True

        try:
            import sounddevice as sd
        except Exception:
            print("[WakeWord] sounddevice no disponible, wake word desactivado")
            return False

        try:
            model = self._load_model()
            self._rec = vosk.KaldiRecognizer(model, self.sample_rate)
            self._rec.SetWords(True)

            self._running = True
            self._thread = threading.Thread(target=self._listen_loop, daemon=True, name="aria-wake-word")
            self._thread.start()

            # Iniciar stream de audio
            self._stream = sd.RawInputStream(
                samplerate=self.sample_rate,
                blocksize=self.chunk_size,
                dtype="int16",
                channels=1,
                callback=self._audio_callback,
            )
            self._stream.start()
            print("[WakeWord] Escucha activada — di una palabra de activación")
            return True
        except Exception as e:
            print(f"[WakeWord] Error iniciando: {e}")
            self._running = False
            return False

    def stop(self):
        """Detiene la detección."""
        self._running = False
        if self._stream:
            try:
                self._stream.stop()
                self._stream.close()
            except Exception:
                pass
            self._stream = None
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=2)
        print("[WakeWord] Escucha detenida")

    def _listen_loop(self):
        """Loop principal de procesamiento de audio."""
        while self._running:
            try:
                data = self._audio_queue.get(timeout=0.5)
            except queue.Empty:
                continue

            if self._rec.AcceptWaveform(data):
                result = self._rec.Result()
            else:
                result = self._rec.PartialResult()

            import json
            try:
                j = json.loads(result)
                text = j.get("text", "") or j.get("partial", "")
                if text:
                    self._check_wake_word(text.lower())
            except Exception:
                pass

    def _check_wake_word(self, text: str):
        """Verifica si el texto contiene una palabra de activación."""
        now = time.time()
        if now - self._last_detection < self._cooldown:
            return

        for wake in self.wake_words:
            if wake in text:
                self._last_detection = now
                print(f"[WakeWord] Detectado: '{wake}' en '{text}'")
                if self.on_detected:
                    try:
                        self.on_detected(wake)
                    except Exception as e:
                        print(f"[WakeWord] Error en callback: {e}")
                break


def crear_detector_desde_entorno(on_detected: Optional[Callable[[str], None]] = None) -> Optional[WakeWordDetector]:
    """Crea un detector usando la ruta del modelo del entorno o la por defecto."""
    import sys
    sys.path.insert(0, r"C:\Users\User\Downloads\AURA\ARIA_APP")
    try:
        import extras_pc
        model_dir = os.path.dirname(extras_pc.ruta_voz())
        # Buscar modelo Vosk en data/vosk/ (donde se descargó) o data/voces/vosk/
        vosk_model = os.path.join(os.path.dirname(model_dir), "vosk", "vosk-model-small-es-0.42")
        if not os.path.exists(vosk_model):
            vosk_model = os.path.join(model_dir, "vosk", "vosk-model-small-es-0.42")
        if os.path.exists(vosk_model):
            return WakeWordDetector(vosk_model, on_detected=on_detected)
    except Exception as e:
        print(f"[WakeWord] Error creando detector: {e}")
        pass
    return None


if __name__ == "__main__":
    # Test rápido
    def on_wake(wake):
        print(f"¡Wake word! {wake}")

    detector = crear_detector_desde_entorno(on_wake)
    if detector:
        if detector.start():
            try:
                while True:
                    time.sleep(1)
            except KeyboardInterrupt:
                detector.stop()
    else:
        print("No se pudo crear detector (falta modelo Vosk o sounddevice)")