import os
from winotify import Notification, audio
from os import getcwd

def Alert(Text):
    icon_path = r"C:\Users\Prottus Manna\Desktop\Optimus2(Hard Coded)(Improved)\logo.png"

    toast = Notification(
    app_id ="Optimus",
    title = "Alert⚠️",
    msg = Text,
    duration = "long",
    icon = icon_path
) 
    toast.set_audio(audio.Default, loop = False)

    toast.add_actions(label = "Click me", launch = "https://www.google.com")
    toast.add_actions(label = "Dismiss", launch = "https://www.google.com")

    toast.show()

