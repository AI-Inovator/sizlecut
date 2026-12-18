"""Local Whisper. No service API, model hub, VAD runtime or network fallback."""
import os,sys,json,argparse,tempfile,subprocess
from pathlib import Path
from production import require, write, project, sha, read
import numpy as np

def offline(event,args):
    if event in ('socket.connect','socket.getaddrinfo','socket.sendto','socket.bind'):
        raise PermissionError('Network access is disabled in the transcription worker')
    if event=='import' and args[0].split('.')[0]=='onnxruntime':
        raise ImportError('This build excludes ONNX Runtime')

def load_model(*,episode=False):
    sys.addaudithook(offline)
    os.environ.update(HF_HUB_OFFLINE='1',HF_HUB_DISABLE_TELEMETRY='1',HF_HUB_DISABLE_IMPLICIT_TOKEN='1',
                      DO_NOT_TRACK='1',TOKENIZERS_PARALLELISM='false')
    from faster_whisper import WhisperModel
    folder=Path(os.environ.get('SIZLECUT_MODEL',Path(__file__).resolve().parents[1]/'model'))
    for name,digest in read(Path(__file__).with_name('model.json')).items():
        require(sha(folder/name)==digest,'The local speech model is incomplete')
    # Keep the original instrumental screening path separate from the speech benchmark.
    compute='default'
    if episode:
        from ctranslate2 import get_supported_compute_types
        if 'int8' in get_supported_compute_types('cpu'):
            compute='int8'
    return WhisperModel(str(folder.resolve()),device='cpu',compute_type=compute,local_files_only=True,
                        cpu_threads=min(6,os.cpu_count() or 2))

def transcribe(model,path,progress=None):
    # Decode only a local container. Never let a playlist start a network request.
    pcm=subprocess.run(['ffmpeg','-v','error','-nostdin','-xerror','-protocol_whitelist','file',
         '-format_whitelist','mov,matroska,webm,avi,mpeg,mpegts,asf,flv,ogg','-i',str(path),
         '-map','0:a:0','-vn','-ar','16000','-ac','1','-f','s16le','-'],
         stdout=subprocess.PIPE,check=True).stdout
    audio=np.frombuffer(pcm,dtype='<i2').astype(np.float32)/32768
    require(audio.size and np.max(np.abs(audio))>.0001,'Episode audio is silent')
    parts,info=model.transcribe(audio,beam_size=5,word_timestamps=True,condition_on_previous_text=False,
                                language=None,vad_filter=False)
    segments=[]
    for s in parts:
        if progress:progress(s.end,len(audio)/16000)
        words=[dict(start=w.start,end=w.end,word=w.word,probability=w.probability) for w in s.words or []]
        if words:
            segments.append(dict(start=s.start,end=s.end,text=s.text,words=words,no_speech_prob=s.no_speech_prob))
    require(segments,'No timed speech was found')
    return dict(segments=segments,language=info.language,duration=len(audio)/16000)

def save_results(result,output):
    output=Path(output)
    output.mkdir(parents=True,exist_ok=True)
    write(output/'transcript.json',result)
    (output/'transcript.txt').write_text(''.join(
        f"[{s['start']:.2f}–{s['end']:.2f}] {s['text'].strip()}\n" for s in result['segments']),encoding='utf8')

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('video',type=Path)
    ap.add_argument('--project-dir',type=Path,default=Path.cwd())
    ap.add_argument('--output-dir',type=Path,default=Path.cwd())
    a=ap.parse_args()
    try:
        project(a.project_dir.resolve(),False)
        save_results(transcribe(load_model(),a.video.resolve(strict=True)),a.output_dir)
    except Exception as e:ap.exit(1,'Blocked. Check intake, local speech model and episode audio. '+str(e)+'\n')
