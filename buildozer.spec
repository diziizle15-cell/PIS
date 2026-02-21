[app]

title = PIS
package.name = pis
package.domain = com.kerem

source.dir = .
source.include_exts = py,png,jpg,kv,atlas,json
source.exclude_patterns = build/*,dist/*,__pycache__/*,*.spec,run.log

version = 1.0.0

requirements = python3,kivy

orientation = portrait
fullscreen = 0

# Network access for prayer time API
android.permissions = INTERNET

# Higher API levels for recent devices
android.api = 33
android.minapi = 24
android.ndk = 25b
android.build_tools = 34.0.0

# Play Store release artifact
android.release_artifact = aab

[buildozer]
log_level = 2
warn_on_root = 1
