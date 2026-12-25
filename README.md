# Masterchef natalizio

I voti ai piatti del menu di Natale, da telefono e tablet. Stessa grafica di [Riciclone](https://github.com/vittoriopolto/riciclone).

## Come funziona

1. `/carica_menu`: scrivi i piatti, uno per riga, divisi tra antipasti, primi, secondi e dolci. Puoi anche incollare il menu intero con i titoli delle portate.
2. Ognuno apre il sito, inserisce il PIN, sceglie il suo nome (o lo aggiunge) e dà un voto da 1 a 10 a ogni piatto. I voti si salvano al tocco e si possono cambiare.
3. `/risultati`: il menu con i voti ricevuti e la media di ogni piatto, in ordine di menu o dalla media più alta alla più bassa. Si aggiorna da solo.

### Più votazioni

`/votazioni` crea una nuova votazione con un nome e un PIN suoi: menu, nomi, voti e risultati sono separati, e quelli delle altre non si toccano. Il PIN inserito all'ingresso decide quale si apre. Chi ha già un PIN memorizzato sul telefono lo cambia da "Hai un altro PIN?", in fondo alla pagina dei voti, oppure aprendo `/entra`.

`/votazioni` e `/coro` si aprono solo con il PIN principale, quello in `.env`. Gli altri PIN stanno nel database sul server, non nella repo.

`/coro` apre il libretto dei canti in PDF. Il file non è nella repo: va copiato sul server in `data/coro.pdf`, e gli aggiornamenti non lo toccano.

Correggere il nome di un piatto conserva i suoi voti; toglierlo li cancella. Chi ha il PIN di una votazione può aprire anche i suoi `/carica_menu` e `/risultati`.

## Installazione sul VPS

Serve un VPS Ubuntu o Debian con Python 3.10 o superiore e Caddy come servizio di sistema. Punta `masterchef-natalizio.phvitto.app` al VPS, poi:

```sh
git clone -b main https://github.com/vittoriopolto/masterchef-natalizio ~/apps/masterchef-natalizio
sudo ~/apps/masterchef-natalizio/deploy/installa.sh
```

Lo script avvia il sito con il tuo utente e lo aggiunge in fondo a `/etc/caddy/Caddyfile`, senza toccare gli altri. Prima ne salva una copia in `Caddyfile.prima-di-masterchef-natalizio`; se Caddy rifiuta la modifica, la annulla.

Dominio, PIN e porta (8019) sono in `.env`. Dopo aver cambiato il PIN: `sudo systemctl restart masterchef-natalizio`.

Per aggiornare: `cd ~/apps/masterchef-natalizio && git pull && sudo ./deploy/aggiorna.sh`. Database e chiave segreta stanno in `data/`.

## Sul proprio computer

```sh
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
MASTERCHEF_DEBUG=1 .venv/bin/python manage.py migrate
MASTERCHEF_DEBUG=1 .venv/bin/python manage.py runserver 0.0.0.0:8000
.venv/bin/python manage.py test
```
