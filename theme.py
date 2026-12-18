"""The look of every MySamriddhi reel (teaching, news, trending, series): one premium design system.

Deep navy base with soft colour glows, glass cards, gold/teal accents, reel-style outlined captions.
The logo stays top-right on a transparent background; the end card repeats it large and centred.
"""

GOLD = "#ffc83d"
CSS = """
*{box-sizing:border-box;margin:0;padding:0}
:root{--gold:#ffc83d;--gold2:#ff9f1c;--ink:#0b1630;--teal:#2ee6a6;--red:#ff5a63;--blue:#4c8dff;
 --glass:linear-gradient(150deg,rgba(255,255,255,.14),rgba(255,255,255,.05));
 --edge:2px solid rgba(255,255,255,.18)}
body{width:1080px;height:1920px;overflow:hidden;color:#fff;position:relative;
 font-family:'Noto Sans Devanagari','Kohinoor Devanagari','Devanagari Sangam MN','Mukta','FreeSans',sans-serif;
 background:linear-gradient(180deg,#0b1a40 0%,#071030 45%,#040a1c 100%)}
/* ---- atmosphere: drifting colour glows, fading dot grid, vignette (drift follows --z = scene progress) ---- */
.glow{position:absolute;border-radius:50%;filter:blur(90px);z-index:0}
.g1{width:900px;height:900px;left:calc(520px + var(--z,0) * -90px);top:calc(-300px + var(--z,0) * 70px);background:rgba(88,101,255,.46)}
.g2{width:820px;height:820px;left:calc(-360px + var(--z,0) * 110px);top:calc(1250px + var(--z,0) * -80px);background:rgba(0,214,170,.26)}
.g3{width:700px;height:700px;left:calc(650px + var(--z,0) * -60px);top:calc(1350px + var(--z,0) * 40px);background:rgba(255,190,50,.20)}
.g4{width:520px;height:520px;left:calc(-200px + var(--z,0) * 80px);top:calc(420px + var(--z,0) * 120px);background:rgba(120,70,255,.22)}
body:before{content:"";position:absolute;inset:0;z-index:0;
 background-image:radial-gradient(rgba(150,190,255,.32) 2px,transparent 2.4px);background-size:54px 54px;
 background-position:calc(var(--z,0) * 24px) calc(var(--z,0) * 24px);
 -webkit-mask-image:radial-gradient(ellipse at 50% 42%,#000 18%,transparent 72%);mask-image:radial-gradient(ellipse at 50% 42%,#000 18%,transparent 72%);opacity:.55}
body:after{content:"";position:absolute;inset:0;z-index:1;pointer-events:none;
 background:radial-gradient(ellipse at 50% 46%,transparent 55%,rgba(0,0,10,.55) 100%)}
.chart{position:absolute;left:0;top:0;opacity:.07;filter:blur(1.5px);z-index:0}
/* ---- top bar: series/label badge left, logo right (transparent, same as every earlier video) ---- */
.top{position:absolute;top:60px;left:60px;right:60px;display:flex;justify-content:space-between;align-items:center;z-index:3}
.logo{height:130px;filter:drop-shadow(0 6px 18px rgba(0,0,0,.45))}
.logo.big{height:230px;margin-bottom:6px}
.brandtxt{font-size:52px;font-weight:800}
.badge{background:var(--glass);border:var(--edge);border-radius:26px;padding:10px 30px 12px;text-align:center;line-height:1.15;
 box-shadow:0 14px 34px rgba(0,0,0,.4),inset 0 1px 0 rgba(255,255,255,.3)}
.badge b{display:block;font-size:46px;font-weight:800;letter-spacing:1px;background:linear-gradient(90deg,#ffe27a,#ffb81f);
 -webkit-background-clip:text;background-clip:text;color:transparent}
.badge small{font-size:29px;color:#cfe0ff;font-weight:700;letter-spacing:2px}
.ribbon{background:linear-gradient(90deg,var(--accent,#ffc83d),#ff9f1c);color:#1a1200;border-radius:60px;padding:14px 38px;
 font-size:40px;font-weight:800;letter-spacing:2px;box-shadow:0 10px 28px rgba(255,160,30,.35)}
.prog{position:absolute;top:212px;left:60px;right:60px;display:flex;gap:10px;z-index:3}
.prog i{flex:1;height:9px;border-radius:6px;background:rgba(255,255,255,.16)}
.prog i.d{background:linear-gradient(90deg,#ffe27a,#ffb81f)}
.prog i.c{background:#fff;box-shadow:0 0 18px rgba(255,255,255,.8)}
/* ---- content area ---- */
.main > div[class=""]{width:100%}
.main{position:absolute;top:262px;bottom:400px;left:70px;right:70px;display:flex;flex-direction:column;
 align-items:center;justify-content:center;gap:40px;text-align:center;z-index:3}
.title{background:linear-gradient(180deg,#ffe58a 0%,var(--accent,#ffc83d) 55%,#ffad1f 100%);color:#1a1200;font-size:78px;line-height:1.25;
 padding:16px 56px 20px;border-radius:64px;font-weight:800;box-shadow:0 10px 0 #b9800f,0 24px 60px rgba(255,170,30,.34),inset 0 3px 0 rgba(255,255,255,.55)}
.heading{font-size:76px;font-weight:800;line-height:1.3;text-shadow:0 6px 30px rgba(0,0,0,.5)}
.warn .title{background:linear-gradient(180deg,#ff8a92,#ff4d57 60%,#e2303c);color:#fff;box-shadow:0 10px 0 #8e1d28,0 24px 60px rgba(255,70,80,.34),inset 0 3px 0 rgba(255,255,255,.4)}
.card{width:100%;background:var(--glass);border:var(--edge);border-left:14px solid var(--accent,#ffc83d);border-radius:36px;
 padding:36px 40px;font-size:64px;font-weight:700;line-height:1.3;display:flex;align-items:center;gap:30px;text-align:left;
 box-shadow:0 22px 50px rgba(0,0,0,.42),inset 0 1px 0 rgba(255,255,255,.28)}
.warn .card{border-left-color:#ff4d57;background:linear-gradient(150deg,rgba(255,90,99,.24),rgba(255,90,99,.07))}
.num{flex:none;width:90px;height:90px;border-radius:50%;background:linear-gradient(180deg,#ffe58a,#ffad1f);color:#1a1200;font-size:52px;
 display:flex;align-items:center;justify-content:center;font-weight:800;box-shadow:0 8px 20px rgba(255,170,30,.45),inset 0 2px 0 rgba(255,255,255,.6)}
.warn .num{background:linear-gradient(180deg,#ff8a92,#e2303c);color:#fff;box-shadow:0 8px 20px rgba(255,70,80,.45)}
.arrow{font-size:54px;color:var(--gold);line-height:.8;text-shadow:0 0 20px rgba(255,200,61,.8)}
.hook{font-size:124px;line-height:1.22;font-weight:800;text-shadow:0 10px 40px rgba(0,0,0,.55),0 0 70px rgba(76,141,255,.35)}
.hl{background:linear-gradient(180deg,#ffe58a,#ffad1f);-webkit-background-clip:text;background-clip:text;color:transparent;
 filter:drop-shadow(0 0 22px rgba(255,190,50,.55))}
.title .hl,.cap .hl{background:none;color:inherit;filter:none}
.sub{font-size:56px;font-weight:700;line-height:1.35;text-shadow:0 4px 20px rgba(0,0,0,.5)}
.big{font-size:78px;font-weight:800;line-height:1.3;text-shadow:0 6px 30px rgba(0,0,0,.5)}
.yel{font-size:60px;font-weight:800;color:var(--gold);text-shadow:0 0 30px rgba(255,200,61,.5)}
.notif{width:100%;background:#fff;color:#10243f;border-radius:34px;padding:24px 32px;display:flex;gap:26px;align-items:center;text-align:left;
 box-shadow:0 22px 50px rgba(0,0,0,.45)}
.notif .bellc{flex:none;width:88px;height:88px;border-radius:50%;background:linear-gradient(180deg,#1b3a73,#0b1630);display:flex;align-items:center;justify-content:center}
.nt{font-size:52px;font-weight:800}.ns{font-size:36px;color:#5b6b85}
.cal{width:430px;background:#fff;border-radius:32px;overflow:hidden;color:#10243f;box-shadow:0 22px 50px rgba(0,0,0,.45)}
.calh{background:linear-gradient(180deg,#ff6a72,#e2303c);color:#fff;font-size:44px;padding:16px;font-weight:800}
.cald{font-size:170px;font-weight:800;line-height:1.15}
.bigpill{font-size:150px;font-weight:800;padding:8px 80px;border-radius:48px;display:inline-block;box-shadow:0 20px 50px rgba(0,0,0,.4),inset 0 3px 0 rgba(255,255,255,.35)}
.t-red{background:linear-gradient(180deg,#ff6a72,#e2303c);color:#fff}.t-green{background:linear-gradient(180deg,#34d99a,#169968);color:#fff}
.t-yellow{background:linear-gradient(180deg,#ffe58a,#ffad1f);color:#1a1200}
.biglabel{font-size:44px;color:#cfe0ff;margin-top:8px}
.capill{font-size:62px;font-weight:800;padding:14px 58px;border-radius:60px;box-shadow:0 12px 30px rgba(0,0,0,.4),inset 0 2px 0 rgba(255,255,255,.4)}
.c-green{background:linear-gradient(180deg,#5cf0be,#22c58b);color:#063b2b}.c-grey{background:linear-gradient(180deg,#c9d2e3,#9aa7bf);color:#1b2840}
.c-red{background:linear-gradient(180deg,#ff7b83,#ff4d57);color:#fff}.c-yellow{background:linear-gradient(180deg,#ffe58a,#ffad1f);color:#1a1200}
/* ---- call-to-action pieces (CTA scene, pop-up nudges, end card) ---- */
.cbox{width:790px;background:#fff;color:#10243f;border-radius:74px;padding:16px 20px;display:flex;align-items:center;gap:24px;
 box-shadow:0 0 0 6px rgba(255,200,61,.55),0 24px 60px rgba(0,0,0,.45)}
.avatar{flex:none;width:80px;height:80px;border-radius:50%;background:linear-gradient(135deg,#c9d2e3,#9aa7bf)}
.ckw{flex:1;text-align:left;font-size:72px;font-weight:800}
.post{background:linear-gradient(180deg,#5b9bff,#2f6df0);color:#fff;font-size:46px;font-weight:800;border-radius:40px;padding:12px 38px}
.sharepill{background:linear-gradient(180deg,#5b9bff,#2f6df0);color:#fff;font-size:58px;font-weight:800;border-radius:60px;padding:16px 58px;
 display:flex;align-items:center;gap:20px;box-shadow:0 18px 40px rgba(47,109,240,.5),inset 0 2px 0 rgba(255,255,255,.4)}
.savepill{background:var(--glass);border:var(--edge);color:#fff;font-size:58px;font-weight:800;border-radius:60px;padding:16px 58px;
 display:flex;align-items:center;gap:20px}
.followrow,.nudge{display:flex;align-items:center;justify-content:center;gap:26px}
.follow{background:linear-gradient(180deg,#ff7b83,#ff3d4a);color:#fff;font-size:66px;font-weight:800;border-radius:60px;padding:18px 70px;
 box-shadow:0 18px 44px rgba(255,61,74,.5),inset 0 3px 0 rgba(255,255,255,.4)}
.nudge{position:absolute;left:0;right:0;bottom:225px;z-index:6}
.row{display:flex;gap:24px;align-items:center;justify-content:center}
.ring{position:relative;display:flex;align-items:center;justify-content:center;padding:34px;margin-bottom:6px}
.ring:before{content:"";position:absolute;inset:0;border-radius:50%;background:radial-gradient(circle,rgba(255,255,255,.14),rgba(255,255,255,0) 68%);
 border:2px solid rgba(255,255,255,.12)}
.done{display:inline-block;background:linear-gradient(180deg,#5cf0be,#1fa971);color:#05301f;font-size:46px;font-weight:800;border-radius:60px;
 padding:10px 44px;letter-spacing:2px;box-shadow:0 14px 34px rgba(34,197,139,.45)}
.tmr{width:100%;background:var(--glass);border:var(--edge);border-radius:40px;padding:26px 40px;display:flex;align-items:center;gap:26px;
 text-align:left;box-shadow:0 22px 50px rgba(0,0,0,.42)}
.tmr small{display:block;font-size:34px;color:#cfe0ff;font-weight:700;letter-spacing:3px}
.tmr b{display:block;font-size:60px;font-weight:800;line-height:1.25}
.tmr .go{flex:none;width:96px;height:96px;border-radius:50%;background:linear-gradient(180deg,#ffe58a,#ffad1f);color:#1a1200;font-size:60px;
 font-weight:800;display:flex;align-items:center;justify-content:center}
.tag2{font-size:44px;font-weight:700;color:#cfe0ff;letter-spacing:1px}
.foot{position:absolute;bottom:58px;left:60px;right:60px;text-align:center;font-size:30px;color:#a9bddf;z-index:3}
.endc{bottom:230px;gap:58px}.endc .logo.big{height:270px}.endc .done{font-size:54px;padding:12px 54px}.endc .follow{font-size:74px}.endc .tmr b{font-size:66px}
.ckw.ph{color:#8a96ad;font-weight:600}
.caret{display:inline-block;width:5px;height:64px;background:#2f6df0;margin-left:6px;vertical-align:middle}
.rule{width:560px;height:6px;border-radius:4px;background:linear-gradient(90deg,transparent,#ffc83d,transparent)}
.tagline{font-size:78px;font-weight:800;line-height:1.3;text-shadow:0 6px 30px rgba(0,0,0,.5)}
.kwpill{background:linear-gradient(180deg,#ffe58a,#ffad1f);color:#1a1200;font-size:62px;font-weight:700;border-radius:60px;padding:14px 56px;
 box-shadow:0 16px 40px rgba(255,170,30,.4),inset 0 3px 0 rgba(255,255,255,.55)}
.kwpill b{font-weight:800}
.pair{display:flex;gap:30px;align-items:center;justify-content:center;width:100%}
/* ---- teaching visuals ---- */
.chartbox{width:100%;background:linear-gradient(160deg,rgba(15,35,78,.92),rgba(7,18,46,.92));border:2px solid rgba(120,170,255,.45);border-radius:34px;padding:16px;
 display:flex;justify-content:center;box-shadow:0 22px 60px rgba(0,0,0,.5),0 0 60px rgba(76,141,255,.18),inset 0 1px 0 rgba(255,255,255,.2)}
.cmp{display:flex;gap:24px;width:100%}
.col{flex:1;background:var(--glass);border-radius:30px;overflow:hidden;border:var(--edge);box-shadow:0 20px 44px rgba(0,0,0,.4)}
.colh{font-size:52px;font-weight:800;padding:16px}
.coli{font-size:52px;padding:24px 14px;border-top:2px solid rgba(255,255,255,.12);line-height:1.3}
.tbl{width:100%;border-collapse:separate;border-spacing:0;font-size:56px;border-radius:26px;overflow:hidden}
.tbl th{background:linear-gradient(180deg,#ffe58a,#ffad1f);color:#1a1200;padding:14px;font-weight:800}
.tbl td{padding:14px;background:rgba(255,255,255,.08);border-bottom:2px solid rgba(255,255,255,.12);font-weight:700}
.fbox{width:90%;background:var(--glass);border:2px solid rgba(120,170,255,.5);border-radius:30px;padding:32px 36px;font-size:62px;font-weight:700;line-height:1.3;
 box-shadow:0 20px 44px rgba(0,0,0,.42)}
.fbox.last{background:linear-gradient(150deg,rgba(46,230,166,.34),rgba(46,230,166,.1));border-color:#2ee6a6}
.proof{position:relative;width:100%;height:760px;border-radius:30px;overflow:hidden;border:4px solid rgba(120,170,255,.6);background:#fff}
.proof .pimg{position:absolute;inset:0;transform:scale(calc(1 + .9 * var(--z,0)))}
.proof img{width:100%;height:100%;object-fit:contain}
.proof .ptr{position:absolute;width:90px;height:90px;margin:-12px 0 0 -12px;z-index:3}
.proof .ring{position:absolute;width:150px;height:90px;border:6px solid #ffc83d;border-radius:46px;transform:translate(-50%,-50%);opacity:calc(var(--z,0) * 1.4);z-index:2;padding:0;margin:0}
.proof .ring:before{display:none}
.proof .plabel{position:absolute;left:0;right:0;bottom:0;background:rgba(5,12,28,.82);font-size:38px;padding:10px;z-index:4}
.safe .main{left:125px;right:125px;bottom:560px}
.safe .cap{left:100px;right:125px;bottom:340px}
.safe .cap div{font-size:66px;max-width:100%;box-sizing:border-box;padding:18px 30px}
/* ---- motion helpers ---- */
.wipe{position:absolute;top:-100px;bottom:-100px;width:40%;left:calc(-60% + var(--p) * 175%);
 background:linear-gradient(90deg,rgba(255,255,255,0),rgba(255,226,122,.55),rgba(255,255,255,0));transform:skewX(-14deg);z-index:7}
.pop{transform:translateY(calc((1 - var(--p)) * 70px)) scale(calc(.86 + .14 * var(--p)));opacity:var(--p)}
.ent .chartbox{clip-path:inset(0 calc((1 - var(--p)) * 100%) 0 0)}
/* ---- captions: big outlined reel captions, the spoken word glows gold ---- */
.cap{position:absolute;left:40px;right:40px;bottom:128px;text-align:center;z-index:5}
.cap div{display:inline-block;background:linear-gradient(180deg,rgba(4,10,26,.5),rgba(4,10,26,.78));border-radius:44px;padding:18px 40px 22px;
 font-size:82px;font-weight:800;line-height:1.28;box-shadow:0 10px 34px rgba(0,0,0,.5)}
.cap span{color:#fff;margin:0 3px;-webkit-text-stroke:0;text-shadow:0 4px 14px rgba(0,0,0,.6)}
.cap span.on{color:var(--gold);text-shadow:0 0 28px rgba(255,200,61,.75),0 4px 14px rgba(0,0,0,.6)}
"""

# Shrinks any text that does not fit its box (and the whole content area if it is too tall),
# so a long Hindi line is made to fit instead of being cut off. Runs on every frame.
FIT_JS = """() => {
  const sel = ['.main .card','.main .title','.main .hook','.main .heading','.main .fbox','.main .sub','.main .big',
               '.main .coli','.main .colh','.main .nt','.main .ckw','.cap div'];
  document.querySelectorAll(sel.join(',')).forEach(e => {
    let fs = parseFloat(getComputedStyle(e).fontSize), n = 0;
    while ((e.scrollWidth > e.clientWidth + 2 || e.scrollHeight > e.clientHeight + 2) && fs > 30 && n++ < 30) {
      fs -= 3; e.style.fontSize = fs + 'px'; }
  });
  const m = document.querySelector('.main');
  if (m && m.scrollHeight > m.clientHeight + 2) { m.style.zoom = Math.max(0.55, m.clientHeight / m.scrollHeight); }
  return true; }"""
