LOCAL MEETING NOTES
===================

Sistema di registrazione e trascrizione offline per Windows.

ISTALLAZIONE
------------
1. Assicurati di avere Python installato (3.8 o superiore).
2. Apri il terminale in questa cartella.
3. Installa le dipendenze:
   pip install -r requirements.txt

UTILIZZO
--------

PASSO 1: REGISTRAZIONE
1. Esegui il comando:
   python record.py

2. Ti verrà mostrata una lista di dispositivi audio.
   - Identifica l'ID del tuo MICROFONO.
   - Identifica l'ID del "Loopback" (Audio di sistema).
     Nota: Se non vedi un dispositivo "Loopback", prova a selezionare i tuoi speaker principali se usano driver standard, oppure abilita il "Stereo Mix" nelle impostazioni audio di Windows.
     Alternativa: sounddevice su Windows con WASAPI supporta il loopback nativamente se il dispositivo è uno speaker. Se lo script fallisce, assicurati che i dispositivi siano attivi.

3. Inserisci gli ID quando richiesto.

4. La registrazione inizia. Premi Ctrl+C per fermare.
   Il file verra' salvato come 'recording.wav'.

PASSO 2: TRASCRIZIONE
1. Esegui il comando:
   python transcribe.py

2. Il sistema scarichera' il modello (solo la prima volta) e processera' l'audio.
   Questo passaggio puo' richiedere tempo su CPU.

3. Al termine, troverai il file 'transcript.txt'.

IL RISULTATO
------------
Apri 'transcript.txt'.
Il testo e' formattato per essere copiato e incollato direttamente in Notion o email.
Ogni riga e' una frase.
Punteggiatura e lettere accentate sono incluse.
I riempitivi (ehm, mh) sono rimossi.
