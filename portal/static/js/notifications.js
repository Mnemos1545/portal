function showLoader() {
    const loader = document.getElementById('fractal-loader');
    if (loader) loader.classList.remove('hidden');
}

function hideLoader() {
    const loader = document.getElementById('fractal-loader');
    if (loader) loader.classList.add('hidden');
}

document.addEventListener('DOMContentLoaded', function() {
    showLoader();
    window.addEventListener('load', hideLoader);
});

async function requestNotificationPermission() {
    if (!("Notification" in window)) {
        console.log("Браузер не поддерживает уведомления");
        return;
    }
    if (Notification.permission !== "granted") {
        await Notification.requestPermission();
    }
}

function showBrowserNotification(title, options = {}) {
    if (Notification.permission === "granted") {
        new Notification(title, options);
    }
}

function notifyUpcomingEvent(eventName, eventTime) {
    showBrowserNotification(`Событие "${eventName}"`, {
        body: `Начнётся в ${eventTime}`,
        icon: '/static/favicon.ico',
        badge: '/static/favicon.ico'
    });
}

requestNotificationPermission();

setInterval(async () => {
    try {
        const response = await fetch('/api/upcoming-events');
        const events = await response.json();
        events.forEach(event => {
            const eventTime = new Date(event.datetime).getTime();
            const now = Date.now();
            const diff = (eventTime - now) / 1000 / 60;
            if (diff > 0 && diff <= 5 && !event.notified) {
                notifyUpcomingEvent(event.title, event.datetime);
                event.notified = true;
            }
        });
    } catch (e) {
        console.error('Ошибка при получении событий', e);
    }
}, 60000);