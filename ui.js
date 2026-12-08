const samples = document.querySelector(".samples");
if (samples) {
  const idea = document.querySelector("#idea");
  samples.hidden = false;
  samples.addEventListener("change", event => {
    if (event.target.value) {
      idea.value = event.target.value;
      event.target.selectedIndex = 0;
      idea.focus();
    }
  });
}

const compose = document.querySelector("form[data-busy]");
if (compose) {
  const submit = compose.querySelector("button:not([type=button])");
  const label = submit.textContent;
  compose.addEventListener("submit", () => {
    submit.disabled = true;
    submit.textContent = compose.dataset.busy;
    compose.setAttribute("aria-busy", "true");
  });
  window.addEventListener("pageshow", () => {
    submit.disabled = false;
    submit.textContent = label;
    compose.removeAttribute("aria-busy");
  });
}

const scheduleForm = document.querySelector(".schedule-form");
const datePicker = document.querySelector(".date-picker");
if (datePicker) {
  document.addEventListener("click", event => {
    if (!datePicker.contains(event.target)) datePicker.open = false;
  });
  datePicker.addEventListener("keydown", event => {
    if (event.key === "Escape") {
      datePicker.open = false;
      datePicker.querySelector("summary").focus();
    }
  });
}
if (scheduleForm) {
  const preview = document.querySelector("#schedule-preview");
  const formatter = new Intl.DateTimeFormat("en-GB", {
    weekday: "long", day: "numeric", month: "long", year: "numeric",
    hour: "numeric", minute: "2-digit", hour12: true, timeZone: "Asia/Karachi"
  });
  function showPostingTime() {
    const day = scheduleForm.elements.date.value;
    const clock = scheduleForm.elements.time.value;
    const instant = new Date(day + "T" + clock + "+05:00");
    preview.hidden = Number.isNaN(instant.getTime());
    preview.textContent = preview.hidden ? "" : formatter.format(instant) + " (Pakistan time)";
  }
  scheduleForm.addEventListener("input", showPostingTime);
  showPostingTime();
}
