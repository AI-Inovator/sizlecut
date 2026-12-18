"""Serial developer measurements using only a generated talk sample. No owner files."""
import difflib, gc, json, os, platform, re, statistics, subprocess, sys, tempfile, time
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import transcribe

TEXT="""When we first opened the station, we had no idea how many people would use the train. The first morning I counted forty people before breakfast. By the end of summer, we needed a second platform just to handle the crowds.
What did you learn about the people who came through the doors? They were neighbors, teachers and students. One woman told us that she could finally get home in time to have dinner with her children.
That conversation changed the way we planned the rest of the route. Before we drew a single line on a map, we asked everyone to describe a normal day. When do you leave for work? How often do you stop at the market? Where do your children go to school?
The biggest surprise was the weekend. We expected empty trains on Sunday mornings. Instead the carriages filled with families who had never seen the ocean. Now the first train leaves at six every morning, even in winter."""

def tokens(result):
    return [(w['word'].strip().casefold(),w['start'],w['end']) for s in result['segments'] for w in s['words']]

def trial(path,name,compute='default',threads=None,beam=5,language=None,reference=None):
    import faster_whisper
    make=faster_whisper.WhisperModel
    def create(*args,**kwargs):
        kwargs.update(compute_type=compute,cpu_threads=threads or min(6,os.cpu_count() or 2))
        return make(*args,**kwargs)
    start=time.perf_counter()
    with patch.object(faster_whisper,'WhisperModel',create):
        model=transcribe.load_model()
    setup=time.perf_counter()-start
    infer=model.transcribe
    def run(*args,**kwargs):
        kwargs.update(beam_size=beam,language=language)
        return infer(*args,**kwargs)
    times=[]
    with patch.object(model,'transcribe',run):
        for _ in range(3):
            start=time.perf_counter()
            result=transcribe.transcribe(model,path)
            times.append(time.perf_counter()-start)
    values=tokens(result)
    ref=reference or values
    diff=difflib.SequenceMatcher(a=[x[0] for x in ref],b=[x[0] for x in values],autojunk=False)
    aligned=[max(abs(ref[a+i][j]-values[b+i][j]) for j in (1,2)) for a,b,n in diff.get_matching_blocks() for i in range(n)]
    changes=[(k,[x[0] for x in ref[a:b]],[x[0] for x in values[c:d]]) for k,a,b,c,d in diff.get_opcodes() if k!='equal']
    sec=statistics.median(times)
    print('SPEECH_RESULT',json.dumps(dict(name=name,seconds=result['duration'],wall_s=sec,
        audio_min_per_min=result['duration']/sec,load_s=setup,trials_s=times,words=len(values),
        similarity=diff.ratio(),max_shift_s=max(aligned,default=None),changes=changes)),flush=True)
    return values

def main():
    assert platform.machine()=='arm64' and sys.platform=='darwin'
    print('CPU',subprocess.check_output(['sysctl','-n','machdep.cpu.brand_string'],text=True).strip(),os.cpu_count(),flush=True)
    with tempfile.TemporaryDirectory() as d:
        path=Path(d)/'talk.m4a'
        voice=Path(d)/'spoken.aiff'
        subprocess.run(['/usr/bin/say','-r','158','-o',str(voice),TEXT],check=True)
        subprocess.run(['ffmpeg','-nostdin','-v','error','-i',str(voice),'-c:a','aac',str(path)],check=True)
        ref=trial(path,'baseline')
        for name,settings in [('int8',dict(compute='int8')),('beam1',dict(beam=1)),('english',dict(language='en')),
                              ('threads',dict(threads=max(1,min(6,os.cpu_count() or 2)-1)))]:
            gc.collect()
            try:trial(path,name,reference=ref,**settings)
            except (RuntimeError,ValueError) as exc:
                if name!='int8':raise
                print('INT8_UNAVAILABLE',exc,flush=True)
        print('VAD excluded by pinned runtime. No timestamp remapping.')
if __name__=='__main__':main()
