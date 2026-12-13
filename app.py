import hmac
import os, base64, io, subprocess, tempfile, shutil
from pathlib import Path
from flask import Flask, request, jsonify, send_from_directory, send_file
from openai import OpenAI
from PIL import Image, ImageOps
Image.MAX_IMAGE_PIXELS = 25_000_000
app=Flask(__name__, static_folder='static')
app.config['MAX_CONTENT_LENGTH']=12*1024*1024
@app.before_request
def require_access():
    if request.path.startswith('/api/'):
        token=os.getenv('STUDIO_ACCESS_TOKEN','')
        if not token:
            return jsonify(error='Настройте STUDIO_ACCESS_TOKEN на сервере.'),503
        if not hmac.compare_digest(request.headers.get('Authorization','').encode(), ('Bearer '+token).encode()):
            return jsonify(error='Требуется токен доступа.'),401
@app.errorhandler(413)
def too_large(error): return jsonify(error='Файл слишком большой (максимум 12 МБ).'),413
styles = {
    'cyberpunk': 'Cyberpunk portrait, neon cyan and magenta lighting, futuristic city, detailed techwear',
    'fantasy': 'Dark fantasy, mysterious magic, dramatic mist, medieval atmosphere and rich textures',
    'viking': 'Norse Viking saga, historically inspired clothing, rugged landscapes, dramatic natural light',
    'metal': 'Epic heavy metal album cover, thunder, steel, mythological imagery, dramatic composition, no text',
    'cinema': 'Cinematic movie still, dramatic lighting, film color grading, natural depth of field',
    'steampunk': 'Victorian steampunk, brass mechanisms, intricate period costumes, warm atmospheric light',
    'gothic': 'Gothic romantic portrait, dark architecture, elegant clothing, chiaroscuro',
    'watercolor': 'Expressive watercolor painting on textured paper, translucent washes and soft edges',
    'comics': 'Bold comic book illustration, thick ink outlines, cel shading, dynamic composition',
    'apocalypse': 'Post-apocalyptic cinematic scene, weathered clothing, ruined environment, atmospheric dust',
}
@app.get('/')
def home(): return send_from_directory('static','index.html')
@app.post('/api/edit')
def edit():
    f=request.files.get('photo'); style=request.form.get('style')
    if not f or (style not in styles and style != 'custom'):
        return jsonify(error='Выберите фото и стиль.'),400
    custom = request.form.get('custom_prompt', '').strip()
    if style == 'custom' and not 1 <= len(custom) <= 2000:
        return jsonify(error='Опишите свой стиль (от 1 до 2000 символов).'),400
    try:
        intensity = int(request.form.get('intensity', '75'))
        if not 0 <= intensity <= 100: raise ValueError()
    except ValueError: return jsonify(error='Интенсивность должна быть от 0 до 100.'),400
    size=request.form.get('size','1024x1024')
    if size not in ('1024x1024','1024x1536','1536x1024'): return jsonify(error='Недопустимый размер.'),400
    description = custom if style == 'custom' else styles[style]
    try:
        im=ImageOps.exif_transpose(Image.open(f.stream)); im.thumbnail((2048,2048)); buf=io.BytesIO(); im.convert('RGBA').save(buf,format='PNG'); buf.seek(0); buf.name='photo.png'
    except Exception: return jsonify(error='Не удалось прочитать изображение.'),400
    if intensity == 0: return jsonify(image='data:image/png;base64,'+base64.b64encode(buf.getvalue()).decode())
    if not os.getenv('OPENAI_API_KEY'): return jsonify(error='Настройте OPENAI_API_KEY на сервере.'),503
    try:
        result=OpenAI().images.edit(model=os.getenv('IMAGE_MODEL','gpt-image-1'),image=buf,prompt='Transform the supplied photo into '+description+f'. Artistic transformation strength: {intensity}/100; lower values retain more of the original appearance, higher values permit stronger stylization. Preserve recognizable identities, age and composition where appropriate.',size=size)
        return jsonify(image='data:image/png;base64,'+result.data[0].b64_json)
    except Exception: return jsonify(error='Ошибка сервиса генерации. Проверьте ключ, модель и баланс.'),502
@app.post('/api/motion')
def motion():
    f=request.files.get('photo'); effect=request.form.get('effect'); size=request.form.get('size')
    if not f or effect not in ('zoom','pan','glow') or size not in ('720x1280','1080x1920','720x720'):
        return jsonify(error='Недопустимые параметры видео.'),400
    if not shutil.which('ffmpeg'): return jsonify(error='Установите FFmpeg на сервере.'),503
    w,h=map(int,size.split('x'))
    try:
        with tempfile.TemporaryDirectory() as tmp:
            src=Path(tmp)/'source.png'; dst=Path(tmp)/'motion.mp4'
            im=ImageOps.exif_transpose(Image.open(f.stream)).convert('RGB'); im.thumbnail((4096,4096)); im.save(src)
            base=f'scale={w*2}:{h*2}:force_original_aspect_ratio=increase,crop={w*2}:{h*2}'
            z="1.08+0.06*(1-cos(2*PI*on/180))" if effect=='zoom' else '1.15'
            x="(iw-iw/zoom)/2" if effect!='pan' else "(iw-iw/zoom)*(0.5+0.4*sin(2*PI*on/180))"
            vf=base+f",zoompan=z='{z}':x='{x}':y='(ih-ih/zoom)/2':d=180:s={w}x{h}:fps=30"
            if effect=='glow': vf+=",eq=brightness='0.045*(1-cos(2*PI*t/6))':eval=frame"
            subprocess.run(['ffmpeg','-v','error','-y','-i',str(src),'-vf',vf,'-frames:v','180','-c:v','libx264','-threads','2','-pix_fmt','yuv420p','-movflags','+faststart',str(dst)],check=True,timeout=120,capture_output=True)
            return send_file(io.BytesIO(dst.read_bytes()),mimetype='video/mp4',download_name='wallpaper.mp4')
    except Exception: return jsonify(error='Не удалось создать видео.'),500
@app.post('/api/ai-motion')
def ai_motion():
    import requests
    url=os.getenv('MOTION_PROVIDER_URL','')
    token=os.getenv('MOTION_PROVIDER_TOKEN','')
    if not url.startswith('https://') or not token:
        return jsonify(error='Настройте HTTPS адаптер генерации видео.'),503
    f=request.files.get('photo')
    prompt=request.form.get('prompt','').strip() or 'Natural subtle facial and body movement, preserve identity.'
    if not f or len(prompt)>2000: return jsonify(error='Недопустимый запрос.'),400
    try:
        im=ImageOps.exif_transpose(Image.open(f.stream)).convert('RGB'); im.thumbnail((1536,1536)); buf=io.BytesIO(); im.save(buf,'JPEG')
        with requests.post(url,headers={'Authorization':'Bearer '+token},files={'photo':('photo.jpg',buf.getvalue(),'image/jpeg')},data={'prompt':prompt},timeout=(15,540),stream=True,allow_redirects=False) as r:
            if r.status_code!=200 or not r.headers.get('Content-Type','').startswith('video/mp4'): raise ValueError('Invalid provider response')
            out=io.BytesIO()
            for chunk in r.iter_content(65536):
                out.write(chunk)
                if out.tell()>80*1024*1024: raise ValueError('Video too large')
            out.seek(0)
            return send_file(out,mimetype='video/mp4',download_name='animation.mp4')
    except Exception: return jsonify(error='Ошибка адаптера видео.'),502

if __name__=='__main__': app.run(host='127.0.0.1',port=5000)
