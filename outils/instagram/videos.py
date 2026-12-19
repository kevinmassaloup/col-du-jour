"""Stories vidéo du Col du jour : question du jour et réponse de la veille, en MP4 1080 × 1920.

Chaque story est une page HTML animée avec l'API Web Animations. Chromium (paquet playwright)
fige l'animation image par image, ffmpeg assemble les images en vidéo H.264 avec une piste son muette.
"""
import html
import subprocess

from visuels import CSS, LEGENDE, MONTAGNES, col_du_jour, date_fr, milliers, numero, profil, virgule

IMAGES_PAR_SECONDE = 30

STYLE = """
.ciel{position:relative;height:1920px;padding:250px 64px 0;background:linear-gradient(#7cc4ec,#dff2fb);overflow:hidden}
.nuit{position:relative;height:1920px;padding:220px 64px 0;background:#13202c;color:#eef3f7;overflow:hidden}
.intro{position:absolute;inset:0;z-index:5;display:grid;place-content:center;justify-items:center;gap:30px;text-align:center}
.bandeau{font:italic 800 64px/1 "Barlow Condensed";background:#ffd100;color:#13202c;padding:10px 30px;border-radius:20px}
.indices{display:grid;grid-template-columns:repeat(3,1fr);gap:16px;margin-top:34px;position:relative;z-index:1}
.indice{border:4px dashed rgba(19,32,44,.25);border-radius:26px;padding:16px 22px;font:600 30px/1.25 Barlow;color:#3d5568;background:rgba(255,255,255,.55)}
.indice small{display:flex;justify-content:space-between;font-size:28px}
.indice small::after{content:"🔒";font-size:24px}
.chiffres{display:grid;grid-template-columns:repeat(3,1fr);gap:20px;margin-top:32px}
.chiffres div{background:#1d2d3b;border-radius:24px;padding:22px 10px;text-align:center}
.chiffres b{display:block;font:700 70px/1 "Barlow Condensed";color:#fff}
.chiffres span{font:600 28px Barlow;color:#9fb0bf}
.plaque{margin-top:36px;background:#fff;color:#13202c;border-radius:40px 40px 22px 22px;overflow:hidden;box-shadow:0 12px 0 rgba(0,0,0,.3)}
.plaque i{display:block;height:34px;background:#ffd100}
.plaque div{padding:26px 40px 34px}
"""

# Fonctions JS communes : A(sélecteur, images clés, début en ms, durée en ms, options)
SCRIPT = """<script>
const A=(s,k,d,t,o)=>document.querySelectorAll(s).forEach((e,i)=>e.animate(k,Object.assign({delay:d+i*((o&&o.pas)||0),duration:t,fill:'both',easing:'cubic-bezier(.2,.8,.2,1)'},o)));
const ENTREE=[{opacity:0,transform:'translateY(30px)'},{opacity:1,transform:'none'}];
const POP=[{opacity:0,transform:'scale(.7)'},{opacity:1,transform:'scale(1.06)',offset:.7},{opacity:1,transform:'none'}];
const DESSIN=[{clipPath:'inset(0 100% 0 0)'},{clipPath:'inset(0 0 0 0)'}];
const SORTIE=[{opacity:1,transform:'none'},{opacity:0,transform:'scale(1.08)'}];
ANIMATIONS
document.getAnimations().forEach(a=>a.pause());
</script>"""


def _page(corps, animations):
    return f"<!doctype html><meta charset=utf-8><style>{CSS}{STYLE}</style>{corps}{SCRIPT.replace("ANIMATIONS", animations)}"


def question(jour, cv=None):
    """Story du col du jour : ouverture sur le numéro, profil qui se dessine, indices, appel à jouer."""
    _, v = cv or col_du_jour(jour)
    n = numero(jour)
    corps = f'''<div class="ciel">{MONTAGNES}
<div class="intro" id="intro" style="background:linear-gradient(#7cc4ec,#dff2fb)">
<div class="borne" id="ib" style="transform:scale(1.5)"><i></i><b>n°{n}</b></div>
<div class="big" id="i1" style="font-size:130px;margin-top:30px">Quel est ce col ?</div>
<div class="bandeau" id="i2">Le col du jour, {date_fr(jour)}</div></div>
<div id="tete" style="display:flex;align-items:center;gap:28px"><div class="borne"><i></i><b>n°{n}</b></div>
<div><div class="big" style="font-size:84px">Le Col du jour</div><div style="font:600 34px Barlow;color:#3d5568;margin-top:8px">{date_fr(jour).capitalize()}</div></div></div>
<div class="carte" id="carte" style="margin-top:50px"><div class="big" style="font-size:92px">Quel est ce col ?</div>
<div style="font:600 34px Barlow;color:#5a6874;margin:16px 0 36px">{virgule(v["longueur"])} km · {virgule(v["pente"])} % de moyenne</div>
<div id="profil">{profil(v, 860, 520)}</div>
<div style="display:flex;gap:20px;margin-top:24px;font:700 26px Barlow;color:#5a6874">{LEGENDE}</div></div>
<div class="indices"><div class="indice"><small>Massif</small>après 2 essais</div><div class="indice"><small>Département</small>après 3 essais</div><div class="indice"><small>Départ</small>après 5 essais</div></div>
<div class="appel" id="appel"><div class="big" style="font-size:58px">À toi de jouer sur lecoldujour.fr</div></div></div>'''
    animations = """
A('#ib',[{opacity:0,transform:'translateY(-120px) scale(1)'},{opacity:1,transform:'scale(1.5)'}],100,500);
A('#i1',[{opacity:0,transform:'translateX(-80px)'},{opacity:1,transform:'none'}],400,450);
A('#i2',POP,800,400);
A('#intro',SORTIE,1700,400,{easing:'ease-in'});
A('#tete',[{opacity:0,transform:'translateY(-40px)'},{opacity:1,transform:'none'}],2000,500);
A('#carte',ENTREE,2150,450);
A('#profil',DESSIN,2500,1400,{easing:'linear'});
A('.indice',ENTREE,4000,400,{pas:150});
A('#appel',POP,4800,450);
A('#appel',[{transform:'none'},{transform:'scale(1.05)'},{transform:'none'}],5400,900,{iterations:2,easing:'ease-in-out'});
"""
    return _page(corps, animations), 7.5


def reponse(jour, cv=None):
    """Story de la réponse : ouverture « Alors, trouvé ? », profil, nom du col sur sa plaque, chiffres, anecdote."""
    c, v = cv or col_du_jour(jour)
    n = numero(jour)
    texte = c["anecdote"] if len(c["anecdote"]) <= 230 else c["resume"]
    nom = html.escape(c["nom"])
    taille = 104 if len(nom) <= 18 else 84 if len(nom) <= 24 else 68
    chiffres = "".join(f'<div><b>{a}</b><span>{b}</span></div>' for a, b in [
        (f'{virgule(v["longueur"])} km', "longueur"), (f'{virgule(v["pente"])} %', "moyenne"), (f'{milliers(v["denivele"])} m', "D+")])
    corps = f'''<div class="nuit">
<div class="intro" id="intro" style="background:#13202c">
<div style="font:700 40px Barlow;color:#ffd100;letter-spacing:.08em;text-transform:uppercase" id="i0">Réponse du col n°{n}</div>
<div class="big" id="i1" style="font-size:150px">Alors, trouvé ?</div></div>
<div id="tete" style="font:700 36px Barlow;color:#ffd100;letter-spacing:.08em;text-transform:uppercase">Réponse du col n°{n} · {date_fr(jour)}</div>
<div id="profil" style="margin-top:36px">{profil(v, 952, 300, sombre=True, etiquettes=False)}</div>
<div class="plaque" id="plaque"><i></i><div><div class="big" style="font-size:{taille}px">{nom}</div>
<div style="font:600 36px Barlow;color:#5a6874;margin-top:14px">{milliers(c["altitude"])} m · depuis {html.escape(v["depart"])} · {html.escape(c["departement"])}</div></div></div>
<div class="chiffres">{chiffres}</div>
<div id="anecdote" style="margin-top:36px;font:400 38px/1.4 Barlow"><b style="color:#ffd100">Le saviez-vous ?</b> {html.escape(texte)}</div>
<div class="big" id="suite" style="margin-top:48px;font-size:52px;color:#ffd100">Maillot jaune ou voiture-balai ?<br>Le n°{n + 1} t'attend sur lecoldujour.fr</div></div>'''
    animations = """
A('#i0',ENTREE,100,400);
A('#i1',POP,400,450);
A('#intro',SORTIE,1600,400,{easing:'ease-in'});
A('#tete',ENTREE,1900,400);
A('#profil',DESSIN,2100,1200,{easing:'linear'});
A('#plaque',[{opacity:0,transform:'translateY(60px) scale(.8)'},{opacity:1,transform:'scale(1.04)',offset:.7},{opacity:1,transform:'none'}],3500,550);
A('.chiffres div',POP,4200,400,{pas:180});
A('#anecdote',ENTREE,5000,500);
A('#suite',ENTREE,6000,500);
"""
    return _page(corps, animations), 12


def rendre(videos, dossier):
    """Écrit chaque story en MP4 dans « dossier ». videos : {nom de fichier: (html, durée en secondes)}."""
    from playwright.sync_api import sync_playwright
    dossier.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        navigateur = p.chromium.launch()
        onglet = navigateur.new_page(viewport={"width": 1080, "height": 1920})
        for nom, (contenu, duree) in videos.items():
            source = dossier / (nom + ".html")
            source.write_text(contenu)
            onglet.goto(source.as_uri())
            onglet.evaluate("document.fonts.ready")
            ffmpeg = subprocess.Popen(
                ["ffmpeg", "-y", "-loglevel", "error", "-f", "image2pipe", "-framerate", str(IMAGES_PAR_SECONDE), "-i", "-",
                 "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo", "-shortest",
                 "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20", "-profile:v", "high",
                 "-c:a", "aac", "-movflags", "+faststart", str(dossier / nom)], stdin=subprocess.PIPE)
            for image in range(int(duree * IMAGES_PAR_SECONDE)):
                onglet.evaluate("t => document.getAnimations().forEach(a => a.currentTime = t)", image * 1000 / IMAGES_PAR_SECONDE)
                ffmpeg.stdin.write(onglet.screenshot(type="jpeg", quality=92))
            ffmpeg.stdin.close()
            if ffmpeg.wait():
                raise RuntimeError(f"ffmpeg n'a pas pu assembler {nom}")
            source.unlink()
        navigateur.close()
