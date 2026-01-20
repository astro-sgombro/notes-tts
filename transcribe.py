import os
import re
import textwrap
from faster_whisper import WhisperModel

def clean_text(text):
    # List of fillers to remove
    # Note: "cioè" can be important, but user requested removal if not semantically relevant. 
    # For automated script, generic removal is the only easy way.
    fillers = ["ehm", "cioè", "mh", "ah", "mmm"]
    
    # Remove fillers (case insensitive, whole words)
    for filler in fillers:
        pattern = r'\b' + filler + r'\b[,.]?'
        text = re.sub(pattern, '', text, flags=re.IGNORECASE)
    
    # Cleanup extra spaces
    text = re.sub(r'\s+', ' ', text).strip()
    return text

def format_transcript(segments):
    full_text = ""
    for segment in segments:
        full_text += segment.text + " "
    
    # Basic sentence splitting on punctuation
    # This is a simple heuristic. 
    # For better results, one might use NLTK or Spacy, but we want 100% local library minimalism if possible.
    # regex split lookbehind: split after [.!?] followed by space or end of string
    sentences = re.split(r'(?<=[.!?])\s+', full_text)
    
    formatted_lines = []
    
    for sentence in sentences:
        cleaned = clean_text(sentence)
        if not cleaned:
            continue
            
        # Ensure max length ~120 chars
        # textwrap.wrap handles splitting at whitespace
        wrapped = textwrap.wrap(cleaned, width=120, break_long_words=False, break_on_hyphens=False)
        formatted_lines.extend(wrapped)
        
    return formatted_lines

def transcribe(audio_file="recording.wav", model_size="small", device="cpu"):
    print(f"Loading model '{model_size}' on {device}...")
    try:
        # compute_type="int8" is good for CPU
        model = WhisperModel(model_size, device=device, compute_type="int8")
    except Exception as e:
        print(f"Error loading model: {e}")
        return

    print(f"Transcribing '{audio_file}'...")
    if not os.path.exists(audio_file):
        print(f"Error: File {audio_file} not found.")
        return

    # Run transcription
    # beam_size=5 is standard for accuracy
    segments, info = model.transcribe(audio_file, beam_size=5, language="it")
    
    print("Detected language '%s' with probability %f" % (info.language, info.language_probability))
    print("Processing segments...")
    
    # faster-whisper returns a generator, so we must iterate
    # We collect them all to format globally
    collected_segments = list(segments)
    
    output_lines = format_transcript(collected_segments)
    
    # Save
    with open("transcript.txt", "w", encoding="utf-8") as f:
        for line in output_lines:
            print(line)
            f.write(line + "\n")
            
    print(f"\n✅ Transcript saved to 'transcript.txt'")

if __name__ == "__main__":
    # Check for file
    target_file = "recording.wav"
    if len(os.sys.argv) > 1:
        target_file = os.sys.argv[1]
        
    transcribe(target_file)
