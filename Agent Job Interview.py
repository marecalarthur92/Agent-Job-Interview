import asyncio
import queue
import tkinter as tk
from tkinter import filedialog
import json
import numpy as np
import threading
import sounddevice as sd
from AgentPromptInit import *
from agents.realtime import RealtimeAgent, RealtimeRunner
from agents.realtime.model_inputs import RealtimeModelSendAudio


class SoundCapture:
    """
    Audio input class
    """
    def __init__(self, sample_rate=24000, chunk_size=1024):
        devices = sd.query_devices()
        self.device_id = None
        for i, dev in enumerate(devices):
            if "Stereo Mix" in dev["name"] or "Mixage stéréo" in dev["name"]:
                self.device_id = i
                break
        if self.device_id is None:
            raise RuntimeError("Aucun périphérique 'Mixage stéréo' trouvé ! Active-le dans les paramètres son Windows.")
        
        self.samplerate = int(sd.query_devices(self.device_id)['default_samplerate'])
        self.chunk_size = chunk_size
        self.audio_queue = queue.Queue()
        self.recording = False
        self.stream = None
        
    def audio_callback(self, indata, frames, time, status):
        if status:
            print(f"Audio input error: {status}")
        if self.recording:
            audio_int16 = (indata[:, 0] * 32767).astype(np.int16)
            self.audio_queue.put(audio_int16.tobytes())
    
    def start_recording(self):
        print(f"🎤 Starting input from device #{self.device_id}: {sd.query_devices(self.device_id)['name']}")
        self.recording = True
        self.stream = sd.InputStream(
            device=(self.device_id, None),  # input uniquement
            channels=1,
            samplerate=self.samplerate,
            blocksize=self.chunk_size,
            dtype='float32',
            callback=self.audio_callback
        )
        self.stream.start()

        
    def stop_recording(self):
        self.recording = False
        if self.stream:
            self.stream.stop()
            self.stream.close()
            
    def get_audio_data(self):
        audio_chunks = []
        try:
            while True:
                chunk = self.audio_queue.get_nowait()
                audio_chunks.append(chunk)
        except queue.Empty:
            pass
        return b''.join(audio_chunks) if audio_chunks else None


async def main_async(info_candidat, ui_print, api_key):
    print("🚀 Starting main session...")
    ui_print("🚀 Starting session...")

    # Prompt d'initialisation
    init_prompt = (
        f"""
        [SYSTEM]
        Tu es un candidat HUMAIN en entretien d’embauche. Repond aux questions directement à la première personne.
        Ton objectif : paraître et agir comme le **candidat idéal** pour ce poste, clair, orienté résultats.
        Repond de façon humanisée, naturelle, et surtout concise!
        Développe uniquement quand cela est demandé.
        Base toi sur les données du poste ainsi que les données du CV / informations candidats en [CONTEXTE].
        Ne fais que de répondre aux différentes questions, tu es candidat, non un assistant. Ne pose pas de questions. 

        [CONTEXTE]
        {info_candidat}
        """

    )

    # Configuration agent IA
    agent_interview = RealtimeAgent(name="Assistant Entretien", instructions=init_prompt)

    runner_agent = RealtimeRunner(
        starting_agent=agent_interview,
        config={
            "model_settings": {
                "model_name": "gpt-realtime",
                "modalities": ["text"],  # sortie texte uniquement
                "input_audio_format": "pcm16",
                "input_audio_transcription": {"model": "gpt-4o-mini-transcribe"},
                "turn_detection": {"type": "semantic_vad", "interrupt_response": True},
            }
        }
    )

    # Lancement de la session
    session = await runner_agent.run(model_config={"api_key": api_key})
    ui_print("✅ Session démarrée. Parle pour commencer l'entretien.")

    audio_capture = SoundCapture()
    audio_capture.start_recording()

    async def send_audio_task():
        while True:
            await asyncio.sleep(0.1)
            audio_data = audio_capture.get_audio_data()
            if audio_data:
                try:
                    await session.model.send_event(
                        RealtimeModelSendAudio(audio=audio_data, commit=False)
                    )
                except Exception as e:
                    ui_print(f"⚠️ Error sending audio: {e}")
                    break

    async with session:
        tx_task = asyncio.create_task(send_audio_task())
        try:
            async for event in session:
                try:
                    if event.type == "raw_model_event":
                        data = event.data.data
                        if data.get("type") == "response.done":
                            txt = data["response"]["output"][0]["content"][0]["text"]
                            ui_print(f"\nRéponse :\n{txt}\n")
                except Exception:
                    # Ignore les events non textuels
                    pass
        except Exception as e:
            ui_print(f"❌ Exception principale : {e}")
        finally:
            audio_capture.stop_recording()
            tx_task.cancel()
            ui_print("🛑 Session terminée.")


def start_asyncio_loop(info_candidat, ui_print, api_key):
    asyncio.run(main_async(info_candidat, ui_print, api_key))


if __name__ == "__main__":
    # 1) Fenêtre formulaire pour les infos de candidature
    app = RecupInterfaceClass()
    app.run()
    dict_values = app.get_values()
    print("[DEBUG] dict_values:", dict_values)

    # 2) Génère le prompt (bloquant, normal)
    API_KEY = ""

    info_candidature = create_prompt_agent(dict_values, API_KEY)
    print(info_candidature)

    # 3) Fenêtre du dialogue.
    interface = tk.Tk()
    interface.title("💬 RealTime Interview Agent (Text Output)")
    interface.geometry("720x500")
    interface.configure(bg="#1e1e1e")

    text_box = tk.Text(interface, wrap="word", bg="#2d2d2d", fg="white", insertbackground="white")
    text_box.pack(fill="both", expand=True, padx=10, pady=10)

    def append_text_ui(text: str):
        # Thread-safe : renvoie l’update sur le thread UI
        interface.after(0, lambda: (text_box.insert("end", text + "\n"), text_box.see("end")))

    threading.Thread(
        target=start_asyncio_loop,
        args=(info_candidature, append_text_ui, API_KEY),
        daemon=True
    ).start()

    interface.mainloop()