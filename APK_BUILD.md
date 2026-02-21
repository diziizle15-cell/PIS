PIS Android Build Notes

1) Requirements (Linux/WSL)
- Python 3.10+
- Java JDK 17
- Android SDK/NDK (Buildozer handles download on first run)
- Build tools for Python extensions

2) Install tools
python3 -m pip install --upgrade pip
python3 -m pip install buildozer cython

3) Debug APK build
buildozer android debug

4) Play Store Release (AAB)
- Release artifact is configured in buildozer.spec:
  android.release_artifact = aab
- Build signed release AAB with keystore env vars:
  P4A_RELEASE_KEYSTORE=/path/to/pis-release.keystore
  P4A_RELEASE_KEYSTORE_PASSWD=***
  P4A_RELEASE_KEYALIAS=piskey
  P4A_RELEASE_KEYALIAS_PASSWD=***
  buildozer android release

5) Output files
- Debug APK: bin/pis-1.0.0-arm64-v8a_armeabi-v7a-debug.apk
- Release AAB (Play Store): bin/pis-1.0.0-arm64-v8a_armeabi-v7a-release.aab
- Keystore backup: keystore/pis-release.keystore

6) Google Play Console upload
- Open Play Console -> Create app
- App name: PIS
- Package name: com.kerem.pis (must stay the same forever)
- Go to Testing -> Internal testing -> Create new release
- Upload .aab file from bin/
- Add release notes and roll out to internal testers
- After checks pass, promote to Production

Important
- Never lose the keystore file or password.
- Future updates must be signed with the same keystore.
- Increase version in buildozer.spec (version = x.y.z) for each new upload.
