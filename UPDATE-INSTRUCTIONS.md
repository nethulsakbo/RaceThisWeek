# Update Race This Week on Windows

These steps assume your existing project folder is the one that already contains `package.json` and the `android` folder. They use Command Prompt.

This update removes the old root `index.html`. After copying the new files, delete that file if it is still in your project folder.

## 1. Unzip the update

1. Download `RaceThisWeek-updated.zip`.
2. Right-click the ZIP and choose **Extract All**.
3. Open the extracted folder. You should see `package.json`, `src`, and `UPDATE-INSTRUCTIONS.md`.

## 2. Copy the update over your existing project

1. Open Command Prompt.
2. Change to your existing project folder. Replace the path below with your real folder:

```bat
cd /d C:\Users\YourName\RaceThisWeek
```

3. Copy the extracted files over the existing project. Replace the source path with the folder you extracted:

```bat
xcopy /E /Y /I "C:\Users\YourName\Downloads\RaceThisWeek-updated\*" "C:\Users\YourName\RaceThisWeek\"
```

If Windows asks whether a destination is a file or a directory, choose **D** for directory.

## 3. Delete files that this update removed

```bat
cd /d C:\Users\YourName\RaceThisWeek
if exist index.html del index.html
```

Do not delete `android`, `src`, `public`, `package.json`, or your own `.git` folder.

## 4. Install and run locally

```bat
cd /d C:\Users\YourName\RaceThisWeek
npm install
npm test
npm run dev
```

Open http://localhost:3000 in the browser. Stop the local server with Ctrl+C when you are done.

## 5. Push to GitHub

Only do this if you want the public site to update. These commands use your existing repository. They do not create a new one.

```bat
cd /d C:\Users\YourName\RaceThisWeek
git status
git add -A
git commit -m "Update calendar, standings, and site fixes"
git push origin main
```

If `git push` asks you to sign in, use your existing GitHub login. After the push, open the repository on GitHub and check **Actions** to confirm the Pages deploy finished.

## 6. Rebuild the Android app

1. Install or open Android Studio, with the Android SDK and JDK 17.
2. In Command Prompt, set the JDK and SDK paths to the folders on your PC. Example paths:

```bat
set JAVA_HOME=C:\Program Files\Android\Android Studio\jbr
set ANDROID_HOME=%LOCALAPPDATA%\Android\Sdk
```

3. Build the debug APK:

```bat
cd /d C:\Users\YourName\RaceThisWeek
npm install
npm run android:apk
```

4. The APK is at:

```bat
android\app\build\outputs\apk\debug\app-debug.apk
```

To open the project in Android Studio instead:

```bat
npm run android:open
```

Then use Android Studio's **Build > Build APK(s)** menu.
