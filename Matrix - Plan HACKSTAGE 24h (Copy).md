# Echipa Matrix — plan de lucru HACKSTAGE

24h, HALO Events Bucuresti · build 12 dec, demo 13 dec · Andrei, Daniel, David

Produsul: **HOOKLAB** — gaseste hook-ul unei piese, genereaza variante de video UGC, le testeaza si scaleaza ce functioneaza. Regula de aur: la ora 18 din 24 nu mai adaugam nimic. Ultimele 6 ore sunt doar pitch, demo si repetitii.

## Cine ce deține

Andrei — produs, pitch, demo

### Ești owner-ul poveștii și al scenei.

- Scrie în prima oră *demo script*-ul: exact cele 6 click-uri pe care le arătăm pe scenă. Tot ce nu e în script nu se construiește.
- Alege o singură piesă demo și pregătește 3 hook-uri reale din ea (clipuri scurte, drepturi ok).
- Construiește pitch-ul de 4 minute: problema artistului, demo live, numere, de ce acum. Plus 10 întrebări grele pregătite pentru Q&A.
- Fă slide-urile (max 8) și un plan B: video de backup cu demo-ul înregistrat, în caz că cedează netul.
- Rolul de PM: la fiecare 3 ore întrebi fiecare unde e și tai scope dacă e nevoie. Tu decizi ce se taie.

Daniel — backend si pipeline-ul AI

### Tu deții motorul: de la piesă la variante de video.

- API minim: upload piesă → detecție hook (energie/refren) → returnează 3 segmente cu timestamp.
- Generarea variantelor: pentru fiecare hook, compune 3 tăieturi diferite (cadru, caption, ritm de tăiere). Fără training de modele — doar apeluri la API-uri existente plus ffmpeg.
- Scor de predicție pentru fiecare variantă (chiar și o euristică simplă, dar explicabilă: hook la începutul clipului, lungime, densitate de tăieturi).
- Totul rulează pe date pre-încărcate ca fallback: dacă pipeline-ul live crapă la demo, aceleași rezultate vin din cache. Asta e obligatoriu, nu opțional.
- Nu folosim vocea sau imaginea unui artist real fără consimțământ — art. 9.2 din regulament. Doar materialul pe care îl aducem noi.

David — frontend si experienta vizuala

### Tu deții ce văd juriul si camera.

- Un singur ecran, trei stări: încarcă piesa → vezi hook-urile pe waveform → vezi grila de variante video cu scorul lor.
- Player care pornește clipul direct din hook. Trebuie să arate bine pe proiector: contrast mare, text mare, fără detalii fine.
- Dashboard-ul de rezultate: ce variantă a câștigat și de ce. Asta e slide-ul care vinde impactul (30% din notă).
- Mock-uiește tot cu date fixe în primele ore, ca să nu aștepți backend-ul. Conectezi la API-ul lui Daniel abia când e gata.
- Pune aplicația pe un link public (Vercel sau similar) până la ora 12 din 24, și ține-l verde.

Toti trei

- Un repo, branch-uri scurte, merge des. Codul se scrie doar în timpul evenimentului — e în regulament.
- Contractul de date (ce trimite frontend-ul, ce răspunde backend-ul) se bate în cuie în prima oră, în scris. Fără el pierdeți 3 ore la integrare.
- Dormiți pe ture, câte 2–3 ore. Nimeni nu pitch-uiește rupt de oboseală.

## Orarul celor 24 de ore

| Ora | Ce se întâmplă |
| --- | --- |
| 0–1 | Demo script, contractul de API, repo, împărțirea task-urilor. Toți trei la masă. |
| 1–6 | Daniel: detecția hook-ului funcționează pe o piesă. David: cele 3 ecrane cu date mock. Andrei: piesa demo, clipurile, scheletul pitch-ului. |
| 6–7 | **Checkpoint 1.** Decidem dacă generarea de variante e fezabilă. Dacă nu, trecem pe variante pre-generate și spunem asta pe scenă. |
| 7–12 | Generarea variantelor plus scorul. Frontend-ul se leagă la API real. Deploy public viu. |
| 12–13 | **Checkpoint 2.** Primul demo complet, de la cap la coadă, cronometrat. Facem lista de bug-uri care chiar contează. |
| 13–18 | Reparăm doar bug-urile din demo script. Cache-ul de fallback. Dashboard-ul de rezultate. Slide-urile finale. |
| 18 | **Feature freeze.** Gata cu codul nou. |
| 18–22 | Trei repetiții complete de pitch, cronometrate la 4 minute. Q&A între noi, cu întrebări răutăcioase. Video de backup înregistrat. |
| 22–24 | Somn, duș, predare. Nimic nou. |

## Cum suntem notati, si unde punem efortul

| Criteriu | Unde se câștigă |
| --- | --- |
| Impact 30% | Numere reale pe dashboard: variante generate, timp economisit, scor de performanță. Andrei le spune, David le arată. |
| Functionalitate 25% | Demo-ul merge live, fără scuze. Daniel ține cache-ul de fallback. |
| Originalitate 20% | Partea de testare și evoluție a variantelor — nu doar „încă un generator de clipuri”. |
| Aplicabilitate 15% | Un artist din Global Records poate folosi asta luni dimineață. Spune exact cum. |
| Prezentare 10% | Repetițiile de la ora 18. Aici se pierd cele mai multe puncte degeaba. |

Plan pentru echipa Matrix · actualizat 12 decembrie 2026