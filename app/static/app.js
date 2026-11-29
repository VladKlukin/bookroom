const tokenKey = "roombook-access-token";
const dateFormat = new Intl.DateTimeFormat("ru-RU", {
    dateStyle: "short",
    timeStyle: "short",
    timeZone: "Asia/Yekaterinburg",
});

function showMessage(element, text, error = false) {
    element.textContent = text;
    element.hidden = !text;
    element.classList.toggle("error", error);
}

async function request(path, { method = "GET", data, token } = {}) {
    const headers = { Accept: "application/json" };
    if (data !== undefined) {
        headers["Content-Type"] = "application/json";
    }
    if (token) {
        headers.Authorization = "Bearer " + token;
    }

    const response = await fetch(path, {
        method,
        headers,
        body: data === undefined ? undefined : JSON.stringify(data),
    });
    if (response.status === 204) {
        return;
    }

    const result = await response.json().catch(() => null);
    if (!response.ok) {
        let message = "Не удалось выполнить запрос.";
        if (typeof result?.detail === "string") {
            message = result.detail;
        } else if (Array.isArray(result?.detail)) {
            message = "Проверьте введённые данные.";
        }
        const error = new Error(message);
        error.status = response.status;
        throw error;
    }
    return result;
}

function setupAuth(form, registration) {
    const status = document.querySelector("#auth-status");
    const submit = form.querySelector('button[type="submit"]');
    form.addEventListener("submit", async (event) => {
        event.preventDefault();
        const data = {
            username: form.elements.username.value.trim(),
            password: form.elements.password.value,
        };
        if (!data.username) {
            showMessage(status, "Укажите имя пользователя.", true);
            return;
        }

        submit.disabled = true;
        showMessage(status, "");
        try {
            if (registration) {
                await request("/auth/register", { method: "POST", data });
                form.reset();
                document.querySelector("#login-form").elements.username.value = data.username;
                window.location.hash = "login";
                showMessage(status, "Аккаунт создан. Войдите с вашим паролем.");
            } else {
                const result = await request("/auth/login", { method: "POST", data });
                sessionStorage.setItem(tokenKey, result.access_token);
                window.location.href = "index.html";
            }
        } catch (error) {
            showMessage(status, error.message, true);
        } finally {
            submit.disabled = false;
        }
    });
}

function makeRow(title, details, action, onClick) {
    const row = document.createElement("li");
    row.className = "row";
    const text = document.createElement("div");
    const name = document.createElement("strong");
    const sub = document.createElement("small");
    name.textContent = title;
    sub.textContent = details;
    text.append(name, sub);

    const button = document.createElement("button");
    button.type = "button";
    button.textContent = action;
    button.addEventListener("click", () => onClick(button));
    row.append(text, button);
    return row;
}

async function setupBookings(form) {
    let token = sessionStorage.getItem(tokenKey);
    const accountLink = document.querySelector("#account-link");
    const roomsStatus = document.querySelector("#rooms-status");
    const status = document.querySelector("#booking-status");
    const roomList = document.querySelector("#room-list");
    const bookingList = document.querySelector("#booking-list");
    const empty = document.querySelector("#booking-empty");
    const submit = form.querySelector('button[type="submit"]');
    const roomSelect = form.elements.room_id;
    const roomNames = new Map();

    function showSignedOut() {
        token = null;
        sessionStorage.removeItem(tokenKey);
        accountLink.textContent = "Войти";
        submit.disabled = true;
        empty.textContent = "Войдите, чтобы увидеть свои брони.";
        empty.hidden = false;
        bookingList.replaceChildren();
    }

    if (token) {
        accountLink.textContent = "Выйти";
        accountLink.addEventListener("click", showSignedOut);
        empty.hidden = true;
    } else {
        showSignedOut();
    }

    function showBookingError(error) {
        if (error.status === 401) {
            showSignedOut();
            showMessage(status, "Сессия закончилась. Войдите снова.", true);
        } else {
            showMessage(status, error.message, true);
        }
    }

    async function loadBookings() {
        if (!token) {
            return;
        }
        try {
            const bookings = await request("/bookings/me", { token });
            const rows = bookings.map((booking) => {
                const name = roomNames.get(booking.room_id) ?? "Переговорная №" + booking.room_id;
                const time = dateFormat.format(new Date(booking.starts_at))
                    + " - " + dateFormat.format(new Date(booking.ends_at));
                const row = makeRow(name, time, "Отменить", async (button) => {
                    button.disabled = true;
                    try {
                        await request("/booking/" + booking.id, { method: "DELETE", token });
                        row.remove();
                        empty.hidden = bookingList.childElementCount > 0;
                        showMessage(status, "Бронь отменена.");
                    } catch (error) {
                        showBookingError(error);
                    } finally {
                        button.disabled = false;
                    }
                });
                row.classList.add("panel");
                return row;
            });
            bookingList.replaceChildren(...rows);
            empty.hidden = rows.length > 0;
        } catch (error) {
            showBookingError(error);
        }
    }

    form.addEventListener("submit", async (event) => {
        event.preventDefault();
        if (!token || !roomSelect.value) {
            return;
        }

        const start = form.elements.starts_at.value;
        const end = form.elements.ends_at.value;
        if (start >= end) {
            showMessage(status, "Окончание должно быть позже начала.", true);
            return;
        }

        submit.disabled = true;
        showMessage(status, "");
        try {
            await request("/bookings", {
                method: "POST",
                token,
                data: {
                    room_id: Number(roomSelect.value),
                    starts_at: start + "+05:00",
                    ends_at: end + "+05:00",
                },
            });
            form.elements.starts_at.value = "";
            form.elements.ends_at.value = "";
            showMessage(status, "Бронь создана.");
            await loadBookings();
        } catch (error) {
            showBookingError(error);
        } finally {
            submit.disabled = !token || roomNames.size === 0;
        }
    });

    try {
        const rooms = await request("/rooms");
        for (const room of rooms) {
            roomNames.set(room.id, room.name);
            roomSelect.add(new Option(room.name, String(room.id)));
            roomList.append(makeRow(room.name, "Мест: " + room.capacity, "Выбрать", () => {
                if (!token) {
                    window.location.href = "login.html";
                    return;
                }
                roomSelect.value = String(room.id);
                form.elements.starts_at.focus();
            }));
        }
        if (!rooms.length) {
            showMessage(roomsStatus, "Переговорных пока нет.");
        }
        submit.disabled = !token || rooms.length === 0;
    } catch {
        showMessage(roomsStatus, "Не удалось загрузить переговорные.", true);
    }

    if (!token) {
        showMessage(status, "Войдите, чтобы создать бронь.");
    }
    await loadBookings();
}

for (const [id, registration] of [["login-form", false], ["register-form", true]]) {
    const form = document.getElementById(id);
    if (form) {
        setupAuth(form, registration);
    }
}

const bookingForm = document.querySelector("#booking-form");
if (bookingForm) {
    setupBookings(bookingForm);
}

