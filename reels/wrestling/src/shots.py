import subprocess, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from spec import *
OUT = os.environ.get('REEL_SHOTS', os.path.dirname(os.path.abspath(__file__)) + '/_work/shots/')
only = sys.argv[1:]
def pw(kfs, idx, speed):
    # piecewise-linear expression in 'on' (output frame index)
    pts = [(k[0] / speed * FPS, k[idx]) for k in kfs]
    e = str(pts[-1][1])
    for i in range(len(pts) - 2, -1, -1):
        (n0, v0), (n1, v1) = pts[i], pts[i + 1]
        seg = '(%g+(%g)*(on-%g)/%g)' % (v0, v1 - v0, n0, max(n1 - n0, 1e-6))
        e = 'if(lt(on,%g),%s,%s)' % (n1, seg, e)
    return e
def run(s):
    name, src, tin, tout, beats, kfs, punch = s
    n = beats * BEAT; dur = n / FPS; speed = (tout - tin) / dur
    z = pw(kfs, 3, speed); cx = pw(kfs, 1, speed); cy = pw(kfs, 2, speed)
    if punch: z = '(%s)*(1+%g*max(0,1-on/6))' % (z, punch)
    vf = []
    vf.append('setpts=(PTS-STARTPTS)/%g' % speed)
    if speed < 0.8: vf.append("minterpolate=fps=%d:mi_mode=blend" % FPS)
    else: vf.append('fps=%d' % FPS)
    vf.append("zoompan=z='%s':x='(%s)*iw-iw/zoom/2':y='(%s)*ih-ih/zoom/2':d=1:s=1080x1920:fps=%d" % (z, cx, cy, FPS))
    cmd = ['ffmpeg', '-v', 'error', '-y', '-ss', '%.3f' % tin, '-t', '%.3f' % (tout - tin + 0.5), '-i', SRC[src],
           '-vf', ','.join(vf), '-frames:v', str(n), '-an', '-c:v', 'libx264', '-crf', '12', '-preset', 'veryfast',
           '-pix_fmt', 'yuv420p', OUT + name + '.mp4']
    subprocess.run(cmd, check=True)
    r = subprocess.run(['ffprobe', '-v', 'error', '-count_frames', '-select_streams', 'v:0', '-show_entries', 'stream=nb_read_frames', '-of', 'csv=p=0', OUT + name + '.mp4'], capture_output=True, text=True)
    print(name, 'speed %.2f' % speed, 'frames', r.stdout.strip(), '/', n, flush=True)
for s in SHOTS:
    if only and s[0] not in only: continue
    run(s)
print('TOTAL beats', TOTAL_BEATS, 'sec', TOTAL_BEATS * BEAT / FPS)
