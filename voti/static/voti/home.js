const app = document.getElementById("app");
const token = document.querySelector("[name=csrfmiddlewaretoken]").value;
const dishes = [...document.querySelectorAll(".dish")];
let queue = Promise.resolve();
let pending = 0;

const chosen = (dish) => dish.querySelector("input:checked")?.value ?? "0";

function show(dish, score) {
  for (const input of dish.querySelectorAll("input")) input.checked = input.value === score;
  refresh();
}

function refresh() {
  let voted = 0;
  for (const dish of dishes) {
    const has = chosen(dish) !== "0";
    voted += has;
    dish.querySelector(".clear").hidden = !has;
  }
  if (!dishes.length) return;
  document.getElementById("voted").textContent = voted;
  [...document.getElementById("pips").children].forEach((pip, i) => pip.classList.toggle("on", i < voted));
}

async function send(dish, score) {
  const error = dish.querySelector(".err");
  let problem;
  try {
    const response = await fetch(app.dataset.vote, {
      method: "POST",
      headers: { "X-CSRFToken": token },
      body: new URLSearchParams({ dish: dish.dataset.id, score }),
      signal: AbortSignal.timeout?.(10000),
    });
    // Il PIN è cambiato, oppure il nome non c'è più: si riparte dall'ingresso.
    if (response.redirected || response.status === 403) return location.reload();
    if (!response.ok) problem = (await response.json()).error;
  } catch {
    problem = "Voto non salvato: controlla la connessione e riprova.";
  }
  if (!problem) dish.dataset.saved = score;
  // Se nel frattempo ha toccato un altro voto, conta quello.
  else if (chosen(dish) === score) show(dish, dish.dataset.saved);
  error.textContent = problem ?? "";
  error.hidden = !problem;
}

function vote(dish) {
  refresh();
  const score = chosen(dish);
  pending++;
  // Uno alla volta, così resta l'ultimo voto toccato.
  queue = queue.then(() => send(dish, score)).finally(() => pending--);
}

for (const dish of dishes) {
  dish.addEventListener("change", () => vote(dish));
  dish.querySelector(".clear").addEventListener("click", () => {
    show(dish, "0");
    vote(dish);
  });
}
refresh();

// Se il menu cambia mentre la pagina è aperta, la ricarica.
setInterval(async () => {
  if (document.hidden || pending) return;
  try {
    const page = new DOMParser().parseFromString(await (await fetch("/")).text(), "text/html");
    const fresh = page.getElementById("app");
    if (!pending && fresh && fresh.dataset.menu !== app.dataset.menu) location.reload();
  } catch {}
}, 10000);
