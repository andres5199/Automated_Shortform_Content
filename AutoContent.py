#AutoContent
import moviepy
from gtts import gTTS
import whisper
import random
import os
from moviepy import VideoFileClip
from moviepy.video.fx.Crop import Crop
from moviepy import AudioFileClip
from moviepy import TextClip
from moviepy import CompositeVideoClip
#from pydub import AudioSegment


from pathlib import Path

BASE = Path(__file__).resolve().parent

AUDIO = BASE / "audio"
VIDEOS = BASE / "videos"
OUTPUT = BASE / "output"


def load_story():
    with open (BASE/"story.txt", "r", encoding="utf-8") as f:
        return f.read()
    
def generate_voice(text):
    tts = gTTS(text)
    tts.save(str(AUDIO / "voice.mp3"))

def get_audio_duration(audio_path):
    audio = AudioFileClip(str(audio_path))
    return audio.duration

def split_into_chunks(text, words_per_chunk = 3):
    words = text.split()
    chunks = []

    for i in range(0, len(words), words_per_chunk):
        chunk = " ".join(words[i:i + words_per_chunk])
        chunks.append(chunk)

    return chunks
    
def generate_subtitles(text, audio_path):
    duration = get_audio_duration(audio_path)
    chunks = split_into_chunks(text)

    segment_time = duration / len(chunks)

    segments = []

    for i, chunk in enumerate(chunks):
        start = i * (segment_time)
        end = (i+1) * segment_time

        segments.append({"start": start, "end": end, "text": chunk})
    
    return segments

def segments_to_moviepy(segments):
    subtitles = []

    for seg in segments:
        subtitles.append(
            (seg["start"], seg["end"], seg["text"])
        )

    return subtitles

'''def generate_subtitles():
    model = whisper.load_model("base")

    result = model.transcribe(str(AUDIO / "voice.mp3"))

    return result["segments"]'''

def choose_video():
    videos = os.listdir(VIDEOS)

    return str(VIDEOS) + "/" + random.choice(videos)

def make_vertical(video_path):

    clip = VideoFileClip(video_path)

    width, height = clip.size
    new_width = height * 9/16

    cropped = crop(clip, width=new_width, height=height, x_center = width/2, y_center=height/2)

    return cropped.resize(height=1920)

def trim_video(video):
    voice = AudioFileClip(AUDIO / "voice.mp3")
    vid = VideoFileClip(video)
    return vid.subclipped(0, voice.duration), voice 

def create_subtitle(segments):
    clips = []

    for seg in segments:

        txt = TextClip(text = seg["text"], font_size = 40, color="green", stroke_color="black", stroke_width=3, size = [1000,1000], method = 'caption')

        txt = txt.with_position(("center", "center"))

        txt = txt.with_start(seg["start"])

        txt = txt.with_end(seg["end"])

        clips.append(txt)


    return clips

def render(video, subtitles, voice):
    final = CompositeVideoClip([video, *subtitles])

    final = final.with_audio(voice)

    final.write_videofile(OUTPUT / "final_video.mp4", fps=30)

def main():
    story = load_story()
    story = load_story()

    generate_voice(story)

    segments = generate_subtitles(story, str(AUDIO / "voice.mp3"))

    video_path = choose_video()

    #video = make_vertical(video_path)

    video, voice = trim_video(video_path)

    subs = create_subtitle(segments)

    render(video, subs, voice)

main()