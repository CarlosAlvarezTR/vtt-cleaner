# VTT Transcript Cleaner
Converts raw WebVTT transcripts (from Teams/Zoom recordings) into clean, consolidated, speaker-attributed text suitable for LLM processing.

What it does
- Strips VTT segment IDs, timestamps noise, and <v> markup tags
- Simplifies speaker names (e.g., "Courson, Josephine" → "Josephine")
- Removes mid-turn backchannel interjections (mhm, yeah, ok)
- Consolidates consecutive segments by the same speaker into single turns
- Outputs clean [HH:MM:SS] Speaker: text format

## Usage
`Basic: print cleaned transcript to terminal
python3 vtt_to_clean.py input.vtt`

`Save to file
python3 vtt_to_clean.py input.vtt output_clean.txt`

`Keep backchannels if desired
python3 vtt_to_clean.py input.vtt output_clean.txt --keep-backchannels
Requirements`

## Requiremenets
`Python 3.8+ (no external dependencies)`