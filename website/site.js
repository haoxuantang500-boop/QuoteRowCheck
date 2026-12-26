const get = (id) => document.getElementById(id);
const flags = [
  {
    name: "Oak worktop",
    calculation: "2 × £125.00 = £250.00",
    quoted: "£275.00",
    difference: "+£25.00",
  },
  {
    name: "Birch shelving",
    calculation: "4 × £72.00 = £288.00",
    quoted: "£263.00",
    difference: "−£25.00",
  },
];
let current = 0;
get("next").addEventListener("click", async () => {
  const next = 1 - current;
  const line = flags[next];
  const nextPage = new Image();
  get("next").disabled = true;
  try {
    nextPage.src = "assets/page-" + (next + 1) + ".jpg";
    await nextPage.decode();
    current = next;
    get("page").textContent = "Page " + (current + 1) + " of 2";
    get("scan").src = nextPage.src;
    get("scan").alt =
      "Page " +
      (current + 1) +
      " with " +
      line.name.toLowerCase() +
      " highlighted";
    get("item").textContent = line.name;
    get("math").textContent = line.calculation;
    get("printed").textContent = "Quoted " + line.quoted;
    get("delta").textContent = line.difference;
    get("progress").textContent = "Flag " + (current + 1) + " of 2";
    document.querySelector(".stage").classList.toggle("other", current === 1);
  } catch {
    get("progress").textContent = "Could not load page. Retry.";
  } finally {
    get("next").disabled = false;
  }
});
const dialog = get("viewer");
const player = dialog.querySelector("video");
dialog.querySelector(".close").onclick = () => dialog.close();
dialog.addEventListener("close", () => player.pause());
dialog.addEventListener("click", (event) => {
  const bounds = dialog.getBoundingClientRect();
  if (
    event.target === dialog &&
    (event.clientX < bounds.left ||
      event.clientX > bounds.right ||
      event.clientY < bounds.top ||
      event.clientY > bounds.bottom)
  )
    dialog.close();
});
get("watch").onclick = () => {
  dialog.showModal();
  if (!player.hasAttribute("src")) player.src = "assets/QuoteRowCheck-demo.mp4";
  if (player.ended) player.currentTime = 0;
  player.play().catch(() => {});
};
player.onerror = () => {
  get("film-note").textContent = "Download the MP4 to watch the tour locally.";
};
