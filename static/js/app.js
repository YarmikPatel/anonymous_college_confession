document.addEventListener("DOMContentLoaded", function () {
    const flashes = document.querySelectorAll(".flash");
    if (flashes.length) {
        setTimeout(() => {
            flashes.forEach((el) => el.remove());
        }, 20000);
    }
});
