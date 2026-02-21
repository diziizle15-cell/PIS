from __future__ import annotations

import datetime as dt
import json
import threading
import time
import urllib.error
import urllib.request
from zoneinfo import ZoneInfo
from zoneinfo import ZoneInfoNotFoundError

from kivy.app import App
from kivy.clock import Clock
from kivy.lang import Builder
from kivy.properties import StringProperty

KV = '''
BoxLayout:
    orientation: 'vertical'
    padding: dp(16)
    spacing: dp(10)
    canvas.before:
        Color:
            rgba: 0, 0, 0, 1
        Rectangle:
            pos: self.pos
            size: self.size

    Label:
        text: 'Python Iftar & Sahur Sayaci'
        color: 0.98, 0.8, 0.1, 1
        font_size: '24sp'
        bold: True
        size_hint_y: None
        height: self.texture_size[1] + dp(4)
        halign: 'left'
        text_size: self.size

    Label:
        text: app.location_text
        color: 0.9, 0.9, 0.9, 1
        font_size: '15sp'
        halign: 'left'
        text_size: self.size

    Label:
        text: app.now_text
        color: 0.9, 0.9, 0.9, 1
        font_size: '18sp'
        halign: 'left'
        text_size: self.size

    Widget:
        size_hint_y: None
        height: dp(1)
        canvas:
            Color:
                rgba: 0.2, 0.2, 0.2, 1
            Rectangle:
                pos: self.pos
                size: self.size

    Label:
        text: app.iftar_time_text
        color: 0.9, 0.9, 0.9, 1
        font_size: '18sp'
        halign: 'left'
        text_size: self.size

    Label:
        text: app.iftar_remaining_text
        color: 0.98, 0.8, 0.1, 1
        font_size: '26sp'
        bold: True
        halign: 'left'
        text_size: self.size

    Label:
        text: app.imsak_time_text
        color: 0.9, 0.9, 0.9, 1
        font_size: '18sp'
        halign: 'left'
        text_size: self.size

    Label:
        text: app.sahur_remaining_text
        color: 0.98, 0.8, 0.1, 1
        font_size: '26sp'
        bold: True
        halign: 'left'
        text_size: self.size

    Label:
        text: app.status_text
        color: 0.75, 0.75, 0.75, 1
        font_size: '14sp'
        halign: 'left'
        text_size: self.size
'''


def get_turkey_timezone() -> dt.tzinfo:
    try:
        return ZoneInfo('Europe/Istanbul')
    except ZoneInfoNotFoundError:
        return dt.timezone(dt.timedelta(hours=3), name='UTC+03')


TZ = get_turkey_timezone()
CITY = 'Golcuk'
COUNTRY = 'Turkey'
STATE = 'Kocaeli'
LATITUDE = 40.7167
LONGITUDE = 29.8167
METHOD = 13
MAX_RETRY = 3
IFTAR_OFFSET_SECONDS = 0
SAHUR_OFFSET_SECONDS = 0


def fetch_day_times(date_obj: dt.date) -> tuple[dt.datetime, dt.datetime]:
    date_str = date_obj.strftime('%d-%m-%Y')
    url = (
        f'https://api.aladhan.com/v1/timings/{date_str}'
        f'?latitude={LATITUDE}&longitude={LONGITUDE}&method={METHOD}&tune=0,0,0,0,0,0,0,0,0'
    )

    payload: dict[str, object] | None = None
    for attempt in range(1, MAX_RETRY + 1):
        req = urllib.request.Request(
            url,
            headers={
                'User-Agent': 'PIS-Iftar-Sayaci/1.0',
                'Accept': 'application/json',
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=10) as response:
                payload = json.loads(response.read().decode('utf-8'))
            break
        except (urllib.error.URLError, TimeoutError):
            if attempt == MAX_RETRY:
                raise
            time.sleep(1)

    if payload is None:
        raise ValueError("API'den gecerli veri alinamadi.")
    if payload.get('code') != 200:
        raise ValueError(f"API hatasi: {payload.get('status', 'Bilinmeyen hata')}")

    data = payload.get('data')
    if not isinstance(data, dict):
        raise ValueError('API veri formati beklenen yapida degil.')

    timings = data.get('timings')
    if not isinstance(timings, dict):
        raise ValueError('API timings verisi eksik.')

    imsak_raw = timings.get('Imsak')
    sunset_raw = timings.get('Sunset')
    if not isinstance(imsak_raw, str) or not isinstance(sunset_raw, str):
        raise ValueError('Imsak veya Sunset saati bulunamadi.')

    imsak_h, imsak_m = map(int, imsak_raw.split(' ')[0].split(':'))
    sunset_h, sunset_m = map(int, sunset_raw.split(' ')[0].split(':'))

    imsak_dt = dt.datetime(
        date_obj.year,
        date_obj.month,
        date_obj.day,
        imsak_h,
        imsak_m,
        0,
        tzinfo=TZ,
    ) + dt.timedelta(seconds=SAHUR_OFFSET_SECONDS)

    sunset_dt = dt.datetime(
        date_obj.year,
        date_obj.month,
        date_obj.day,
        sunset_h,
        sunset_m,
        0,
        tzinfo=TZ,
    ) + dt.timedelta(seconds=IFTAR_OFFSET_SECONDS)

    return imsak_dt, sunset_dt


def format_remaining(delta: dt.timedelta) -> str:
    total_seconds = max(0, int(delta.total_seconds()))
    hours = total_seconds // 3600
    minutes = (total_seconds % 3600) // 60
    seconds = total_seconds % 60
    return f'{hours:02d}:{minutes:02d}:{seconds:02d}'


class PISApp(App):
    location_text = StringProperty(f'Konum: {STATE}/{CITY}, {COUNTRY} (Degirmendere)')
    now_text = StringProperty('Su an: -')
    iftar_time_text = StringProperty('Sonraki iftar (gunes batimi): yukleniyor...')
    iftar_remaining_text = StringProperty('Iftara kalan sure: --:--:--')
    imsak_time_text = StringProperty('Sahur bitisi (imsak): yukleniyor...')
    sahur_remaining_text = StringProperty('Sahurun bitmesine kalan: --:--:--')
    status_text = StringProperty('Durum: Vakitler aliniyor...')

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.maghrib_dt: dt.datetime | None = None
        self.imsak_dt: dt.datetime | None = None
        self.fetch_in_progress = False
        self.last_iftar_alert_date: dt.date | None = None
        self.last_sahur_alert_date: dt.date | None = None

    def build(self):
        return Builder.load_string(KV)

    def on_start(self) -> None:
        self._fetch_initial_async()
        Clock.schedule_once(self._tick, 0)

    def _schedule_tick(self) -> None:
        now = dt.datetime.now(TZ)
        delay = max(0.05, 1.0 - (now.microsecond / 1_000_000.0))
        Clock.schedule_once(self._tick, delay)

    def _fetch_initial_async(self) -> None:
        if self.fetch_in_progress:
            return
        self.fetch_in_progress = True
        threading.Thread(target=self._initial_worker, daemon=True).start()

    def _initial_worker(self) -> None:
        try:
            now = dt.datetime.now(TZ)
            today = now.date()
            tomorrow = today + dt.timedelta(days=1)

            today_imsak, today_maghrib = fetch_day_times(today)
            need_tomorrow_imsak = now >= today_imsak
            need_tomorrow_maghrib = now >= today_maghrib

            tomorrow_imsak: dt.datetime | None = None
            tomorrow_maghrib: dt.datetime | None = None
            if need_tomorrow_imsak or need_tomorrow_maghrib:
                tomorrow_imsak, tomorrow_maghrib = fetch_day_times(tomorrow)

            next_imsak = tomorrow_imsak if need_tomorrow_imsak else today_imsak
            next_maghrib = tomorrow_maghrib if need_tomorrow_maghrib else today_maghrib

            if next_imsak is None or next_maghrib is None:
                raise ValueError('Vakit hesaplanamadi.')

            Clock.schedule_once(lambda _dt: self._on_fetch_success(next_maghrib, next_imsak), 0)
        except (urllib.error.URLError, ValueError, KeyError) as exc:
            Clock.schedule_once(lambda _dt: self._on_fetch_error(exc), 0)

    def _fetch_next_maghrib_async(self, target_date: dt.date) -> None:
        if self.fetch_in_progress:
            return
        self.fetch_in_progress = True

        def worker() -> None:
            try:
                _, maghrib_dt = fetch_day_times(target_date)
                Clock.schedule_once(lambda _dt: self._on_maghrib_success(maghrib_dt), 0)
            except (urllib.error.URLError, ValueError, KeyError) as exc:
                Clock.schedule_once(lambda _dt: self._on_fetch_error(exc), 0)

        threading.Thread(target=worker, daemon=True).start()

    def _fetch_next_imsak_async(self, target_date: dt.date) -> None:
        if self.fetch_in_progress:
            return
        self.fetch_in_progress = True

        def worker() -> None:
            try:
                imsak_dt, _ = fetch_day_times(target_date)
                Clock.schedule_once(lambda _dt: self._on_imsak_success(imsak_dt), 0)
            except (urllib.error.URLError, ValueError, KeyError) as exc:
                Clock.schedule_once(lambda _dt: self._on_fetch_error(exc), 0)

        threading.Thread(target=worker, daemon=True).start()

    def _on_fetch_success(self, maghrib_dt: dt.datetime, imsak_dt: dt.datetime) -> None:
        self.maghrib_dt = maghrib_dt
        self.imsak_dt = imsak_dt
        self.iftar_time_text = f"Sonraki iftar (gunes batimi): {maghrib_dt.strftime('%d.%m.%Y %H:%M')}"
        self.imsak_time_text = f"Sahur bitisi (imsak): {imsak_dt.strftime('%d.%m.%Y %H:%M')}"
        self.status_text = 'Durum: Veri guncel'
        self.fetch_in_progress = False

    def _on_maghrib_success(self, maghrib_dt: dt.datetime) -> None:
        self.maghrib_dt = maghrib_dt
        self.iftar_time_text = f"Sonraki iftar (gunes batimi): {maghrib_dt.strftime('%d.%m.%Y %H:%M')}"
        self.status_text = 'Durum: Iftar vakti guncellendi'
        self.fetch_in_progress = False

    def _on_imsak_success(self, imsak_dt: dt.datetime) -> None:
        self.imsak_dt = imsak_dt
        self.imsak_time_text = f"Sahur bitisi (imsak): {imsak_dt.strftime('%d.%m.%Y %H:%M')}"
        self.status_text = 'Durum: Sahur vakti guncellendi'
        self.fetch_in_progress = False

    def _on_fetch_error(self, exc: Exception) -> None:
        self.status_text = f'Durum: Hata ({exc}). 60 saniye sonra tekrar denenecek.'
        self.fetch_in_progress = False
        Clock.schedule_once(lambda _dt: self._fetch_initial_async(), 60)

    def _ring(self, event_name: str) -> None:
        # Android-friendly fallback: system bell may be silent, but keeps hook in place.
        if event_name == 'iftar':
            self.status_text = 'Durum: IFTAR VAKTI!'
        else:
            self.status_text = 'Durum: SAHUR BITTI!'

    def _tick(self, _dt: float) -> None:
        now = dt.datetime.now(TZ)
        self.now_text = f"Su an: {now.strftime('%d.%m.%Y %H:%M:%S')}"

        if self.maghrib_dt is not None:
            if now >= self.maghrib_dt:
                self.iftar_remaining_text = 'Iftara kalan sure: 00:00:00'
                if self.last_iftar_alert_date != now.date():
                    self.last_iftar_alert_date = now.date()
                    self._ring('iftar')
                self._fetch_next_maghrib_async(now.date() + dt.timedelta(days=1))
            else:
                self.iftar_remaining_text = (
                    f'Iftara kalan sure: {format_remaining(self.maghrib_dt - now)}'
                )

        if self.imsak_dt is not None:
            if now >= self.imsak_dt:
                self.sahur_remaining_text = 'Sahurun bitmesine kalan: 00:00:00'
                if self.last_sahur_alert_date != now.date():
                    self.last_sahur_alert_date = now.date()
                    self._ring('sahur')
                self._fetch_next_imsak_async(now.date() + dt.timedelta(days=1))
            else:
                self.sahur_remaining_text = (
                    f'Sahurun bitmesine kalan: {format_remaining(self.imsak_dt - now)}'
                )

        self._schedule_tick()


if __name__ == '__main__':
    PISApp().run()
