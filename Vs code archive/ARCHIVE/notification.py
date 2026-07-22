from plyer import notification

notification.notify(
    title="Python Notification",
    message="This notification has a small icon!",
    app_icon="icon.ico",   # must be .ico
    timeout=5
)
