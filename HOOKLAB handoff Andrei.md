Andrei · produs, pitch, demo și PM · echipa Matrix, HACKSTAGE

# Povestea, scena și cine taie ce

Tu deții ce aude juriul: demo script-ul de care se ține toată echipa, materialele demo cu drepturile în regulă, pitch-ul de 4 minute și răspunsurile la Q&A. Ca PM decizi ce se taie la fiecare checkpoint.

## La ora 18 din 24 trebuie să existe

1. Demo script-ul de 6 click-uri, aprobat de echipă din prima oră.
2. Piesa demo cu acordul autorului și b-roll-ul filmat de voi.
3. Pitch-ul de 4:00 și 8 slide-uri cu numerele reale.
4. Răspunsuri scurte la 13 întrebări grele.
5. Videoul de backup înregistrat și lista de scenă bifată.

[Orar](#orar) [Unelte](#unelte) [Pas cu pas](#pasi) [Demo script](#demo) [Pitch](#pitch) [Q&A](#qa) [PM](#pm) [Scena](#scena)

## Orarul tău pe 24 de ore

0 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 17 18 19 20 21 22 23

Demo script + contract

Piesa, b-roll, drepturi

Schelet pitch + slide-uri

Check 1

Q&A + test real

Check 2

Slide-uri finale + cache

3 repetiții + video backup

Somn

Aliniat la planul echipei. Blocurile închise la culoare sunt momentele în care toată echipa se oprește.

## Tehnologiile și uneltele tale

| Ce | Cu ce |
| --- | --- |
| Produsul | HOOKLAB: Next.js pe Vercel (David), Python FastAPI + librosa + ffmpeg pe Railway (Daniel), textele scrise de Claude (claude-opus-5-5). |
| Repo | Un singur repo GitHub `hooklab`, cu `api/` și `web/`. Îl creezi tu la ora 0. |
| Slide-uri | Google Slides sau Keynote, maxim 8, exportate și în PDF. |
| Video de backup | OBS Studio sau înregistrarea de ecran din sistem, cu sunet. |
| Materiale | Telefonul pentru b-roll vertical. Piesa demo cu acordul autorului. |
| Coordonare | Grupul echipei pentru checkpoint-uri și orice schimbare de contract. |

Nu ai nevoie să scrii cod. Trebuie să știi să explici în două propoziții cum se găsește hook-ul (energie, repetiție, beat) și cum se calculează scorul (hook 30, durată 25, ritm 25, text 20).

## Ghidul pas cu pas

1 ora 0–1

### Demo script-ul și contractul

Primul lucru: scrii cele 6 click-uri (tabelul de mai jos e propunerea mea) și le citești echipei. Tot ce nu e în script nu se construiește. Apoi stai lângă Daniel și David cât citesc contractul de API. Creezi repo-ul `hooklab` pe GitHub și le dai acces.

**Gata când:** Scriptul e scris și echipa l-a aprobat. Repo-ul există și au acces amândoi.

2 ora 1–3

### Materialele demo, cu drepturile în regulă

- **Piesa demo** (mp3 sau wav, 2–4 minute, cu refren clar). Doar o piesă pentru care aveți acordul scris al autorului, de exemplu a unui prieten producător, sau una cu licență care permite folosirea. Fără vocea unui artist real fără consimțământ (art. 9.2).
- **Versurile refrenului** într-un rând, pentru câmpul „notes”. Ajută textele generate.
- **15–20 clipuri b-roll** filmate vertical cu telefonul, 8–15 s fiecare: lumini, oraș noaptea, mâini pe instrumente, căști, sneakers, lumini de scenă. Fără fețe recognoscibile. Le dai lui Daniel în `api/assets/broll/` și 3 dintre ele lui David pentru mock.
- **Un număr pentru problemă, cu sursă.** Cel mai bine îl iei azi de la cineva de la Global Records sau Selly: „câte clipuri faceți la o lansare și cât durează unul?”. Astfel ai și o validare reală pentru juriu.

**Gata când:** Daniel are piesa și b-roll-ul. David are 3 clipuri și un mp3 pentru mock. Ai acordul autorului piesei în scris (și un mesaj e suficient).

3 ora 3–6

### Scheletul pitch-ului și slide-urile

Scrii textul pe blocurile de timp de mai jos și faci primele 8 slide-uri în Google Slides (sau Keynote). Text puțin, numere mari. Locurile pentru cifrele reale le lași goale până la ora 15.

**Gata când:** Poți spune pitch-ul o dată, cu cronometrul, chiar și cu golurile.

4 ora 6–7

### Checkpoint 1: decizi live sau cache

Daniel îți dă timpul pentru 9 variante. Sub 60 s: live. 60–120 s: tăiați un stil. Peste 120 s: cache pe scenă și o spui deschis. Tu decizi, folosind lista de tăieri de mai jos.

**Gata când:** Decizia e luată și anunțată echipei.

5 ora 7–12

### Q&A și testul real

Pregătești răspunsurile la întrebările grele de mai jos. Dacă se poate, faci testul real pe TikTok. Vorbești cu cel puțin o persoană de la Global Records sau Selly despre cum fac azi clipurile: e și sursa numărului din slide 2, și răspunsul la „Aplicabilitate”.

Impactul cântărește 30% și se referă la views și engagement. Dacă aveți un cont de TikTok sau Instagram al echipei, postați la ora 8–9 primele 3 variante pe piesa demo (doar dacă autorul piesei e de acord) și notați views-urile la ora 18 și înainte de pitch. E un test mic și real. Spuneți exact cât e, chiar dacă e puțin, și nu îl prezentați ca dovadă că scorul funcționează.

**Gata când:** Ai răspuns scurt la fiecare întrebare și cel puțin o discuție reală cu un om din industrie.

6 ora 12–13

### Checkpoint 2: primul demo complet

Rulezi scriptul pe link-ul public, cu cronometrul. Notezi unde se pierde timpul. Strângi listele de bug-uri și tai tot ce nu e în script.

**Gata când:** O singură listă de bug-uri prioritizată, maxim 5 pe om.

7 ora 13–18

### Slide-urile finale și verificarea cache-ului

Pui numerele reale în slide-uri, de pe dashboard. Verifici cu Daniel că varianta câștigătoare din cache arată bine, pentru că ea e plasa de siguranță. Afli costul real al unei rulări.

**Gata când:** Slide-urile sunt finale și cache-ul demo e în git.

8 ora 18–22

### Trei repetiții și videoul de backup

Trei rulări complete, cronometrate la 4:00, pe laptopul de scenă. După fiecare, Daniel și David vă pun întrebări răutăcioase din lista de Q&A. Înregistrezi demo-ul cu OBS Studio sau cu înregistrarea de ecran din macOS/Windows, cu sunet, ca video de backup.

**Gata când:** Ultima repetiție intră în 4:00 și videoul de backup e salvat local.

9 ora 22–24

### Somn și predare

Nimic nou. Verifici lista de scenă de mai jos o dată, apoi dormi.

**Gata când:** Lista de scenă e bifată.

## Demo script-ul propus: 6 click-uri, 2 minute

| Minut | Click | Ce spui | Ce se vede |
| --- | --- | --- | --- |
| 0:50 | 1. Alege piesa demo | „Asta e o piesă nouă. Nimeni din sală n-a auzit-o. O dau aplicației.” | Caut hook-urile, apoi waveform-ul |
| 1:05 | 2. Click pe Hook 1 | „În 10 secunde a găsit cele 3 momente care rămân în cap. Ascultați refrenul.” (3 s de sunet, apoi pauză) | Piesa pornește din refren |
| 1:20 | 3. Generează 9 variante | „Un creator ar face asta manual o zi. Noi facem 9 variante, 3 stiluri pe fiecare hook.” Vorbești peste bara de progres. | Clipurile apar unul câte unul |
| 2:00 | 4. Click pe un clip | „Fiecare clip pornește direct cu hook-ul, taie pe beat, are text scris pentru TikTok.” | Clip vertical cu sunet |
| 2:20 | 5. Câștigătoarea | „Și acum partea care contează: ce variantă postezi prima și de ce.” Citești explicația și cele 3 numere. | Scor, bare, explicație |
| 2:40 | 6. Descarcă / copiază textul | „E gata de postat. Azi.” | Download sau text copiat |

David are același tabel. Dacă îl schimbi, anunță-i pe amândoi.

## Scheletul pitch-ului de 4 minute

| Timp | Bloc | Ce spui |
| --- | --- | --- |
| 0:00–0:30 | Problema | Un artist lansează o piesă. Ca să afle ce prinde pe TikTok are nevoie de zeci de clipuri scurte, testate. Azi se fac manual, unul câte unul, și majoritatea nu ajung să fie testate. Folosește un singur număr, cu sursă, sau ce v-a spus cineva de la Global Records/Selly azi. |
| 0:30–0:50 | Soluția într-o propoziție | „HOOKLAB găsește hook-ul piesei, face din el variante de clipuri, le scorează și îți spune pe care s-o postezi prima.” |
| 0:50–2:50 | Demo live | Cele 6 click-uri din tabelul de mai sus. Nu explici tehnologia, arăți rezultatul. |
| 2:50–3:30 | Impact | Numerele de pe dashboard: variante generate, secunde de generare, ore de montaj economisite (spui clar că e estimare: 40 min pe variantă). Dacă ați făcut testul real pe TikTok, aici arăți views-urile reale. |
| 3:30–3:50 | Aplicabilitate | Luni dimineață: artistul din Global Records încarcă single-ul, echipa de social primește 9 clipuri, rețeaua Selly le distribuie pe cele câștigătoare, iar views-urile reale reantrenează scorul. |
| 3:50–4:00 | Închidere | Echipa Matrix, trei oameni, 24 de ore. Încheiați cu varianta câștigătoare pornită pe ecran. |

### Slide-urile, maxim 8

| # | Titlu | Conținut |
| --- | --- | --- |
| 1 | HOOKLAB | Numele, propoziția-soluție, echipa. |
| 2 | Problema | Un singur număr mare, cu sursă. O imagine: zeci de clipuri făcute manual. |
| 3 | Cum funcționează | Patru pași în linie: piesă, hook-uri, 9 variante, câștigătoarea. |
| 4 | Demo | Slide gol cu „Live”. Treci pe browser. |
| 5 | Impact | Cele 3 numere de pe dashboard, mari. Plus views reale dacă le aveți. |
| 6 | De ce e original | Nu e încă un generator de clipuri: testează și alege, iar bucla de views îl face mai bun. |
| 7 | Luni dimineață | Cum îl folosește un artist din Global Records și rețeaua Selly. Siguranță: art. 9.2, doar material cu acord. |
| 8 | Mulțumim | Link-ul public și un QR, ca juriul să încerce. |

## Întrebările grele pentru Q&A (3 minute)

| Întrebarea | Linia de răspuns |
| --- | --- |
| Cum știți că scorul prezice views? | Azi e o euristică explicabilă (hook în prima secundă, durată, ritm, text scurt), bazată pe ce se știe despre formatul scurt. Pasul următor e calibrarea pe views reale din conturile partenerilor. Nu pretindem că e un model antrenat. |
| Prin ce diferă de CapCut sau de unelte care taie clipuri din videouri lungi? | Pornim de la audio, nu de la un video existent, și nu ne oprim la generare: comparăm variante și alegem una. Dacă nu ești sigur ce face un produs concret, spune „din ce știm” și nu inventa. |
| Ce faceți cu drepturile și cu imaginea artiștilor? | Art. 9.2: nu folosim vocea sau imaginea nimănui fără acord. Piesa demo e folosită cu acordul autorului, b-roll-ul l-am filmat noi, nu generăm chipuri sau voci. |
| Unde e AI-ul aici? | Analiza audio (energie, repetiție, beat) găsește hook-urile, Claude scrie textele pentru fiecare stil, scorul alege câștigătoarea. Fără modele antrenate în 24h, intenționat. |
| A mers live sau din cache? | Răspunde exact ce s-a întâmplat. Dacă ați folosit cache, spune-o și explică de ce există. |
| Cât costă o rulare? | Un apel la Claude pentru texte plus câteva zeci de secunde de CPU pentru ffmpeg. Cereți-i lui Daniel costul real măsurat înainte de ora 18 și spuneți cifra lui. |
| Cum scalează la 100 de artiști? | Randarea e paralelizabilă pe servere obișnuite, fără GPU. Fiecare piesă e independentă. |
| De unde vine b-roll-ul pe termen lung? | Din materialele artistului (backstage, repetiții) sau din biblioteci licențiate. Aplicația doar îl taie pe ritm. |
| Postați automat? | Nu azi. Exportăm clipul și textul. Integrarea cu programarea postărilor e pasul următor. |
| Care e modelul de business? | Abonament pentru case de discuri și manageri, sau inclus în pachetul de lansare al unei rețele de creatori ca Selly. |
| Ce construiți în următoarele 30 de zile? | Bucla de views reale care reantrenează scorul, mai multe stiluri, export direct în conturi. |
| De ce acum? | Formatul scurt decide azi ce piese cresc, iar echipele de social nu au timp să testeze zeci de variante pentru fiecare lansare. |
| Ce ați tăiat ca să terminați? | Spune sincer ce ați tăiat la checkpoint-uri. Juriul apreciază disciplina de scope. |

Regula: răspuns în maxim 20 de secunde, apoi te oprești. Dacă nu știi, spui ce ați măsurat și ce ați face să aflați.

## Rolul de PM: checkpoint-uri și ce se taie

### Ce întrebi și când

| Ora | Ce întrebi |
| --- | --- |
| 3 | Daniel are hook-uri pe piesa ta? David are starea 1 și 2 pe mock? |
| 6–7 | Checkpoint 1: câte secunde durează 9 variante? Decizi live sau cache. |
| 9 | Scorul și textele merg? Daniel are Dockerfile-ul? |
| 12–13 | Checkpoint 2: demo complet pe link-ul public, cronometrat. Lista de bug-uri, maxim 5 pe om. |
| 15 | Cache-ul demo e în git? Slide-urile au numerele reale? |
| 18 | Feature freeze. Tu îl anunți și tu îl aperi. |

### Lista de tăieri, în ordine

| Ordine | Ce tai primul | Cu ce înlocuiești |
| --- | --- | --- |
| 1 | Textele scrise de Claude | Șabloane fixe. Daniel le are deja ca fallback. |
| 2 | 3 stiluri pe hook | 2 stiluri, 6 variante. |
| 3 | Waveform cu regiuni | Trei butoane cu scorul hook-ului, fără waveform. |
| 4 | Generarea live pe scenă | Cache-ul demo, spus deschis pe scenă. |
| 5 | Backend pe Railway | Tunel de pe laptopul lui Daniel. |

## Lista de scenă

- Laptopul de scenă la priză, adaptor HDMI și USB-C verificate cu proiectorul sălii.
- Chrome în fullscreen, zoom 125%, notificări oprite, tab-ul deschis pe link-ul public.
- Fișierul piesei demo pe Desktop, cu un nume scurt.
- Hotspot de telefon pregătit. Videoul de backup pe Desktop, testat cu sunet.
- Slide-urile exportate și în PDF, pe stick și în cloud.
- Cine vorbește și cine dă click e stabilit. Cronometru la vedere: 4:00.

Handoff Andrei · echipa Matrix · HACKSTAGE, 12–13 decembrie 2026 · rolurile și orarul vin din planul echipei.