# Moviola User Manual

Moviola is a video, audio and photo editor that works **on your own computer**: it doesn't need the internet, doesn't ask for an
account and doesn't upload your files anywhere. You can use it to cut and arrange clips, add music, subtitles, a logo or a title,
cover faces, clean up a voice, retouch photos and save the result in whatever format you need: for social media, for WhatsApp, for
YouTube or for your archive.

This manual is organized **by what you want to do**. You don't need to know anything about editing: each technical word is explained
the first time it appears, and there is a [glossary](#strange-words-explained) at the end.

> **Version:** 2.2.0 · **License:** GNU GPL v3 or later (free software) · **Code:** https://github.com/diego-bertelli/moviola
>
> The screenshots show the program in Spanish. Moviola's interface is also available in English: change the language at the top right
> of the start screen. The buttons named in this manual are the English ones.

---

## Contents

**Getting started**

1. [Installing Moviola](#1-installing-moviola) (Windows and Linux)
2. [Your first video in five minutes](#2-your-first-video-in-five-minutes)
3. [Getting to know the screen](#3-getting-to-know-the-screen)

**Editing**

4. [Moving around the video](#4-moving-around-the-video)
5. [Cutting and arranging](#5-cutting-and-arranging)
6. [Adding videos, photos, music and voices](#6-adding-videos-photos-music-and-voices)
    - [Putting one video on top of another](#putting-one-video-on-top-of-another)
7. [Removing all the silences at once](#7-removing-all-the-silences-at-once)
8. [Finding scenes and making YouTube chapters](#8-finding-scenes-and-making-youtube-chapters)

**What is said**

9. [Adding subtitles (and translating them)](#9-adding-subtitles-and-translating-them)
10. [Editing by deleting words](#10-editing-by-deleting-words)

**Picture and sound**

11. [Correcting light and color](#11-correcting-light-and-color)
12. [Adding a logo or a title](#12-adding-a-logo-or-a-title)
13. [Making a setting change over time](#13-making-a-setting-change-over-time)
14. [Covering faces or objects, and changing the background](#14-covering-faces-or-objects-and-changing-the-background)
15. [Improving the sound](#15-improving-the-sound)
16. [Transitions, speed and slow motion](#16-transitions-speed-and-slow-motion)

**Audio only and photos**

17. [Editing an audio file](#17-editing-an-audio-file)
18. [Editing a photo](#18-editing-a-photo)

**Finishing**

19. [Exporting: saving the finished video](#19-exporting-saving-the-finished-video)
20. [Making many videos at once](#20-making-many-videos-at-once)
21. [Saving the project to continue later](#21-saving-the-project-to-continue-later)

**More**

22. [Making a video from photos](#22-making-a-video-from-photos)
23. [Downloading a video from YouTube](#23-downloading-a-video-from-youtube)
24. [Letting the graphics card do the heavy work](#24-letting-the-graphics-card-do-the-heavy-work)
25. [Moviola on your phone (Android)](#25-moviola-on-your-phone-android)
26. [Keyboard shortcuts](#26-keyboard-shortcuts)
27. [Common problems](#27-common-problems)

[Strange words, explained](#strange-words-explained) · [About Moviola](#about-moviola)

---

## 1. Installing Moviola

### On Windows

Moviola runs on 64-bit **Windows 10 and 11**.

1. Go to the releases page: https://github.com/diego-bertelli/moviola/releases
2. Download `Moviola-<version>-instalador.zip` (about 290 MB).
3. Unzip it (right click → *Extract all…*).
4. Double-click **`Instalar-Moviola.bat`**.

A black window opens (the “console”) that reports what it is doing in eight steps. **It does not ask for administrator rights**: it
installs only for your user. Don't click inside that window while it works; nothing bad happens if you do, but it's tidier to leave it
alone.

Besides Moviola, the installer **asks** whether you want to download the tools that some features use. They are all free and open, and
you can skip any of them and add it later by running the installer again:

| Tool | What for | Size |
|---|---|---|
| **whisper** and a model | Listening to the voice and writing the subtitles | from 148 MB (the recommended one, 574 MB) |
| **yt-dlp** and **Deno** | Downloading videos from YouTube | 23 MB and 41 MB |
| **DeepFilterNet** | Cleaning up the voice | 27 MB |
| **AI for the image** | Upscaling and slow motion with AI | 477 MB download, about 70 MB installed |
| Faces, background, objects | Covering faces, removing the background, tracking objects | 230 KB, 15 MB and 74 MB |
| Separate voice and music | Keeping only the voice or only the music | 166 MB |
| Translation | Translating subtitles without internet | 373 MB |
| **U²-Net** and **LaMa** | In Photos mode: removing the background of objects or animals, and erasing what you don't want | 176 MB and 208 MB |

Everything it downloads is checked with a **checksum** (a fingerprint of the file): if it doesn't match, it isn't installed. When it
finishes there are shortcuts in the Start menu and on the desktop, and Moviola projects (`.moviola`) open with a double click.

The first time, at the end, the installer checks that Moviola starts. It can take a couple of minutes because your antivirus scans the
new files: that's normal.

> Windows may show a blue warning (“Windows protected your PC”) because the installer isn't signed with a paid certificate. If you
> downloaded it from the official page, click *More info → Run anyway*.

### On Linux (Debian, Ubuntu, Linux Mint)

There is a `.deb` package for 64-bit Linux Mint 22, Ubuntu 24.04 and Debian 13 or newer.

1. Download `moviola_<version>_amd64.deb` from the same releases page.
2. Install it with a double click, or from a terminal (with internet, because it downloads what it needs):

   ```
   sudo apt install ./moviola_<version>_amd64.deb
   ```

While installing it downloads **everything without asking**: whisper, yt-dlp with Deno (for YouTube) and the AI models, about 2.3 GB
in total, so don't install it on a metered connection or with little disk space. If something didn't download,
`moviola-componentes --todo` (without `sudo`) tries again.

Moviola appears in the menu, and `.moviola` projects open with a double click. AI features run on the processor.

> Moviola needs **FFmpeg 6 or newer**. Mint 22, Ubuntu 24.04 and Debian 13 already include it; Linux Mint 21 and Debian 12 include an
> older one, which isn't enough for exporting.

### Updating and uninstalling

**Updating:** same as installing. The new version replaces the old one and keeps your settings.

**Knowing whether there is a new version:** in **About**, the **Check for updates** button asks and, if there is one, **See the
download** opens the page. The first time, the start screen also asks whether you want Moviola to let you know by itself: if you
accept, it checks when it opens, at most once a day. You turn it on and off with **Tell me when there is a new version**, in “About”.

To find out, Moviola asks GitHub, where the versions are published. It sends nothing of yours; as with any website, GitHub sees which
internet address the request comes from. It doesn't download or install anything on its own, and if there's no internet nothing
happens.

**Uninstalling on Windows:** from *Settings → Apps → Installed apps → Moviola*, or with `Desinstalar-Moviola.bat` inside the program
folder. It asks one by one about what was downloaded separately (whisper, the models).

**Uninstalling on Linux:** `sudo apt remove moviola`.

In both cases, **your videos and projects are left untouched**.

---

## 2. Your first video in five minutes

If you have never edited, start here. You are going to trim the beginning and the end of a video and save it ready to send.

1. Open Moviola and press **Edit a video**. Pick the file (or drag it onto the window). If Moviola isn't in your language, change it
   right there, at the top right.
2. Press **Space** to watch it. When you reach the point where you want it to start, pause with **Space** again.
3. Press **Split** (or the **S** key): the video is now cut in two at that point.
4. Click the piece on the left (it turns coral) and press **Delete and close up** (or the **Delete** key). The rest moves to the start
   by itself.
5. Do the same with the end: take the red line to where you want it to finish, **Split**, select the piece on the right and **Delete
   and close up**.
6. Press **Export…** (top right), choose **Light** quality if it's for WhatsApp, and **Export**.
7. When it finishes, **Show in folder** takes you to the new file.

Your original video **did not change**: Moviola always saves the result to a separate file. If you made a mistake at any step,
**Ctrl + Z** undoes it.

---

## 3. Getting to know the screen

### The start screen

![Moviola's start screen](manual/01-inicio.png)

The buttons are in three columns: projects on the left, what you want to edit in the middle and what is built from something else on
the right.

| Button | What for |
|---|---|
| **Create a project** | You pick videos, photos and audio together and Moviola builds the edit with all of it |
| **Open a project** | Continue a saved piece of work (`.moviola` file) |
| **Edit a photo** | Enter **Photos** mode ([chapter 18](#18-editing-a-photo)) |
| **Edit audio** | Open an audio file to cut and clean it ([chapter 17](#17-editing-an-audio-file)) |
| **Edit a video** | Open a video and start working. You can also drag the file onto the window |
| **Process several** | Apply a preset to many videos at once ([chapter 20](#20-making-many-videos-at-once)) |
| **Video from photos** | Make a video from photos ([chapter 22](#22-making-a-video-from-photos)) |
| **Download from YouTube** | Download a video to edit it ([chapter 23](#23-downloading-a-video-from-youtube)) |

**Create a project:** in the dialog, select everything that goes in (several can be selected with `Ctrl` or `Shift`). Videos and
photos are placed one after another on the video track, in the order chosen; audio files, also in sequence, on an audio track. If you
choose only audio, it is an audio project. At the end it offers to save it.

The last projects you opened appear below. If Moviola closed unexpectedly (a power cut, for example) with unsaved changes, this is
where it offers to **Recover it**.

With a project open, the **Home** button in the top bar returns to this screen without closing anything. **Back to the project** (or
`Esc`) leaves you where you were.

Moviola opens almost any format: MP4, MOV, MKV, AVI, WebM, MPG and many more; audio such as MP3, WAV, FLAC or OGG; and photos (JPG,
PNG, WebP and others).

### The file picker

![Moviola's file picker](manual/12-selector.png)

Every time Moviola asks you for a file (**Open…**, **Add videos or photos…**, **Save as…**, the export folder) this picker appears,
the same on Windows, Linux and the phone. Videos, photos (also HEIC and camera RAW) and audio are shown with a thumbnail; an audio
file without cover art shows a note and its length.

- **Where it starts.** At the top are buttons for the usual folders (Desktop, Documents, Videos, Pictures, Music, Downloads), the
  computer's disks and, if a project is open, its folder. A USB stick plugged in later appears the next time you open the picker.
  Network drives are not shown (on Linux, neither is anything mounted over the network, nor mounted clouds: cifs, nfs, sshfs, rclone,
  s3fs, gcsfuse…; nor such a folder located inside an ordinary folder).
- **Choosing.** One click marks the file and **Open** (or double click, or Enter) opens it. A folder is entered with one click. To add
  several, click each one, or **Shift + click** for a range of the list, or **Ctrl + A** for everything in the folder.
- **The path.** The field at the top shows where you are: you can type or paste another folder and press Enter.
- **Sorting and viewing.** The sort button cycles from *Newest first* to *By name* and *Largest first*; the other one switches between
  a thumbnail grid and a list.
- **Keyboard.** The arrows, **Home** and **End** move through the list; **Backspace** (or **Alt + ↑**) goes up a folder; typing the
  first letters of a name jumps to that file; **Esc** cancels.
- **Files that are only in the cloud.** If you use OneDrive with “Files On-Demand”, a file you never opened on this computer is not on
  the disk: Windows downloads all of it as soon as anyone reads it. That's why the picker doesn't make a thumbnail: it shows a cloud
  and says “In the cloud: it downloads when you open it”. You can choose and open it anyway; it downloads at that moment.
- **Dropping.** If you drag a file onto the picker, it takes you to its folder and leaves it marked.
- **If you prefer the Windows or Linux one.** **Use the system file picker…** continues the same request with the system dialog, and in
  **About** you can make that the default.

Moviola only shows what belongs to the user and isn't hidden or part of the system, and it doesn't leave those folders.

### The editing screen

![The editing screen](manual/02-edicion.png)

| Area | What it's for |
|---|---|
| **Top** | The **Photos · Audio · Video** selector, the file name and its details, **Home**, **Open…**, **Save**, the **Acceleration** control (CPU or GPU), **With a preset…** and **Export…** |
| **The viewer** | What you see in the current frame, with effects, logo and subtitles |
| **Below the viewer** | The **frame** number and the **time**, and the buttons to play, step forward and step back |
| **The right panel** | Three tabs: **Clip** (volume, fades, speed and everything else about the selected clip), **Effects** (its effects and transition) and **Files** (the project's videos and audio, and the buttons to add more). The number on each tab says how many effects or files there are |
| **The tool strip** | Just above the timeline, in five groups: mark a range, cut, undo and redo, what is said (silences, subtitles, edit by text) and picture (scenes, edit in Photos, scopes). On the right, snap and zoom. On the phone, Split, Delete, Undo and Redo stay in view, and the **More** button shows the rest. |
| **The timeline** | The edit. Each track is a row: **V1** is the video, **A1** its sound, and **A2**, **A3**… the music or voices you add |

**The selector at the top** shows what you have open. If you press **Audio** with a video open (or **Video** with an audio file),
Moviola asks you for the file; before that, if there are unsaved changes, it asks. Going to **Photos** and back loses nothing.

On a small screen some tools show only the icon; hovering the mouse over them says what they do.

The **red line** across the timeline is the **playhead**: it marks the instant the viewer shows. Almost everything you do happens “at
the playhead”.

The audio tracks show the sound **waveform**: tall peaks are voice or noise, flat parts are silence. It helps you find where to cut
without listening to everything.

> **A video is a succession of pictures.** Each picture is called a **frame**. A “30 fps” video shows 30 frames per second. Moviola
> lets you go frame by frame, so you can cut exactly where you want.

---

## 4. Moving around the video

- **Space**: play or pause.
- **← / →**: one frame back or forward.
- **Shift + ← / →**: one second back or forward.
- **Home / End**: go to the start or the end.
- **J / K / L**: one second back, pause, play (as in professional editors).
- **One click on the timeline** takes the playhead there.
- **Ctrl + mouse wheel** (or `+` / `−`) zooms the timeline in or out; `0` (or **Fit**) shows everything again.

Some formats (HEVC video from new phones, files from professional cameras) can't be played directly in the window. In that case
Moviola prepares by itself, in the background, a **light copy** for viewing (called a **proxy**) and shows a progress bar. Meanwhile
you can go through the video frame by frame. The exported file always comes from the original, not from the copy.

---

## 5. Cutting and arranging

**Cutting at a point:** take the playhead to the place and press **Split** (or **S**). The clip is cut in two.

**Deleting a clip:** click it (it turns coral) and press **Delete and close up** (or **Delete**). The gap closes by itself: what comes
after moves to the left.

**Deleting a range:** mark where it starts with **In** (**I**) and where it ends with **Out** (**O**), and press **Delete range and
close up**. To keep only that range and throw away the rest, use **Crop**. **Clear marks** (or **Esc**) removes them.

**Removing something without moving what follows:** select the clip (or mark the range) and press **Delete and leave black** (or
**Shift + Delete**). Its place is left black and everything else stays where it was, including the music and the videos on top.

- The sound of that piece goes away with the picture. If you want it to continue, use **Only the picture to black**, in the **Clip**
  tab.
- That black can be filled: drop another clip there, or pull the edge of the clip next to it. Nothing moves.
- To close it, click the black stretch and press **Close the gap** (or **Delete**): what follows moves up. If there is a video on top
  there, or the voice is still sounding, you have to move or remove that first.
- With the last piece of the film no black is left: it simply ends earlier. To end in black, add a black photo at the end.

**With the mouse:**

- **Drag a clip** to put it before or after another. The **Clip** tab also has **◀ Move earlier** and **Move later ▶**. You choose what music or a voice does: see
  [When clips move](#when-clips-move-what-each-audio-does).
- **Pull the edge** of a clip to shorten it (or lengthen it, if the original file has more material).
- **Snap** sticks edges to the playhead, to marks and to other cuts, so that no one-frame gaps are left. Hold **Alt** while dragging to
  release it for a moment. **Esc** cancels the drag. If you found the beat of a music clip
  ([section 6](#6-adding-videos-photos-music-and-voices)), it also snaps to each beat.

**Editing picture and sound separately:** **Detach audio** (in the **Clip** tab) unsticks the sound from the video, so you can cut one
without the other. It still goes with the picture; if you want it to stay put, choose **Fixed in the film**.

**If there is a video placed on top** ([chapter 6](#putting-one-video-on-top-of-another)): **Split** cuts everything the red line
crosses, including what is on top. When you delete a clip or a range, what was on top of it goes too, and when you move a clip, what is
on top travels with it.

**Undo and redo:** **Ctrl + Z** and **Ctrl + Y**. It works with everything, including group cuts.

---

## 6. Adding videos, photos, music and voices

If you already know everything that is going in, **Create a project** builds it in one go from the start screen.

**Adding videos or photos:** in the **Files** tab, **Add videos or photos…**, or drag the files onto that panel. Each photo goes in as
a clip of a few seconds that you can lengthen. Each file appears with its buttons **At the end** (puts it at the end of the edit),
**At the playhead** (inserts it where the red line is) and **Put on top** (puts it over what is already there, without moving anything:
see [Putting one video on top of another](#putting-one-video-on-top-of-another)).

**Adding music or a voice:** with **Add audio…**, in the same tab. The audio goes to a new track (A2, A3…) from the playhead, and you
can drag it wherever you like.

### When clips move: what each audio does

Select the clip of the music, a voice, or a sound you detached from its video. In the **Clip** tab, **When clips move** section:

- **Goes with the video:** it follows the picture it plays over. If you move that clip, the sound goes with it, and if it crosses a cut that
  comes apart, it is cut there. If that part is left black, it keeps playing. For a voice, an effect or a separate microphone.
- **Fixed in the film:** no change to the clips moves it. For background music. It has a **pin** on the timeline.

A new audio already comes with one set: **fixed** if it spans several clips or accompanies the whole film, and **with the video** if it fits in
one. You can change it at any time. **Deleting** a range is different: it removes that time from the whole film, fixed music included.

If moving a clip makes two sounds fall at the same moment, one goes to another track and both are heard.

**Volume and fades:** they are set in the **Clip** tab. A **fade** is a gradual entry or exit: the sound rises or falls little by
little, or the picture appears from black (or white). **Mute the audio** switches off a whole track without deleting it.

**If the music is longer than the video**, the exported file ends with the last picture and the music is cut there. On the timeline you
see all of it, but the total time (next to the current time) tells you how long the video will be. To keep it from ending abruptly:
move the playhead to the end of the video, click the music, **Split**, delete what is left over and give it a fade **Out** of 2 or 3
seconds.

**Making the music go down when someone talks:** select a clip on the music track and turn on **Lower it when the video's audio is
talking**. This technique is called **ducking**: while the voice sounds, the music goes down; when the voice stops, it comes back. The
voice of videos placed on top counts too.

**Syncing audio recorded separately.** If you recorded the sound with another device (a recorder, a lapel microphone, your phone),
Moviola puts it in exactly the right place:

1. Add it with **Add audio…**, more or less where it goes.
2. Select that clip and press **Sync with the camera audio** (in the **Clip** tab). Moviola compares the two sounds and moves it to the
   exact spot, with an error of less than two thousandths of a second.
3. It offers to **Mute the camera audio**, so that only the good one remains.

It works even if you have already cut the video. If the two audios didn't record the same thing, it tells you and moves nothing.
Everything is undone with **Ctrl + Z**.

**Cutting to the beat of the music.** Moviola can listen to a piece of music and mark each **beat**: what you would tap with your foot.

1. Select the music clip (or the audio of a video that has music) and, in the **Clip** tab, **Rhythm** section, press **Find the
   beat**. It takes a few seconds.
2. A yellow line appears on the timeline at each beat, and the panel says how many beats per minute the music has.
3. With **Snap** on, the playhead and clip edges stick to those marks: take the playhead near one and cut with **S**, or drag the edge
   of a clip, and the cut falls right on the beat. With **Alt** held down it doesn't snap.

If the marks came out at double or half of what you would tap (it happens to every detector), press **Half** or **Double**. **Half**
keeps one mark out of two, keeping the one closest to the playhead: first put the playhead on a strong beat. To correct a single mark,
take the playhead there and press **Add or remove a mark at the playhead** (or the **M** key); with the music playing, **M** lets you
mark the beat by hand.

The marks follow the clip if you move or cut it, and are saved with the project. They change nothing in what is exported: they are a
guide for cutting. It works best with music that has a clear beat; if it can't find a clear rhythm, it tells you and marks nothing.
The beat can be searched for in clips between 5 seconds and 20 minutes long.

**Measure the project volume** (in the **Clip** tab) tells you how loud the exported video will sound.

### Putting one video on top of another

It is used to show two things at once: your face in a corner while something else is seen, a detail over the general shot, or a video
that covers another for a while without cutting what's underneath.

1. Add the video to the **Files** panel, as usual.
2. Take the red line to where it has to appear and press **Put on top** on that file.

The video goes to a new lane, **Video 2**, above the film, and is left selected. Unlike **At the playhead**, it moves nothing: what is
underneath stays the same and, while the one on top lasts, is covered by it. It comes in with its sound, which goes on a separate audio
track (A2, A3…) and is added to the one below: if you don't want it, lower its volume or mute that track.

**In a box.** With that clip selected, the **Clip** tab shows **Position in the picture**. Under **How it looks** choose **In a box**:
the video shrinks and what's underneath shows around it.

- **Position**: corners, edges or center. Or **drag the box in the viewer** and drop it wherever you like.
- **Size**: how much it takes up, as a percentage of the picture width. **Margin**: how far it sits from the edge.
- **Opacity**: lower it so what is underneath shows through. It also works full screen.

**Making it move, grow or appear gradually.** Position, size and opacity are animated with keyframes
([chapter 13](#13-making-a-setting-change-over-time)): for example, a box that starts small in a corner and grows to fill the whole
picture. With the position animated, dragging the box in the viewer sets a keyframe there. That clip's **fades** make it appear and
disappear while showing what's underneath (they don't go to black).

**Making it follow something in the video below.** Under **Stick to an object**, press **Mark one in the viewer…** and click the person
or thing that moves in the video below. Moviola tracks it and moves the box with it. If that object was already marked, choose it from
the list and press **Stick**. You get position keyframes, which you can adjust one by one.

**Moving and cutting it.** It is a free clip, like the music: drag it to change when it happens, or pull its edges to shorten or
lengthen it, and none of that moves the rest. Changing its speed doesn't either. **Delete** removes it without leaving a gap to close.

**Entering or leaving with a transition.** Select the top clip and, in the **Effects** tab, under *Transitions*, choose one **On
entry**, one **On exit**, or both: dissolve, fade through black or white, grain, slide, wipe or circle. It goes against whatever is
visible underneath at that moment. If the video below ends while the one on top is coming in, Moviola offers exactly the amount they
overlap. The sound follows along by itself. Pixelate and zoom in are only for the main track, and if you move the clip down to the main
track the transitions go away: there they go between two clips that touch
([chapter 16](#16-transitions-speed-and-slow-motion)).

**A third one.** If you put another video on top where there is already one, it goes to **Video 3**, which covers **Video 2**. With **▲
Move up a track** and **▼ Move down a track** (**Clip** tab), or by dragging the clip from one lane to the other, you choose which one
is in front. There are three video tracks at most: the main one and two on top. On the phone, the main one and one
([chapter 25](#25-moviola-on-your-phone-android)).

**Moving a clip from one line to another.** A clip on the main track can be taken to **Video 2** or **Video 3**, with its sound: drag
it up to that lane, or press **▲ Move on top** (**Clip** tab). Where it was is left black, and nothing moves. To bring it down, drag it
to the film or press **▼ Move to the main track**:

- if there is a black stretch there, it goes in without moving anything (if it doesn't fit, Moviola says how much is left over);
- if there is another clip, it goes in at the nearest cut and what follows moves.

On the main track a clip is always full screen: if it was in a box, it loses it. This way you can build an edit with one piece on one
line and the next on the other, overlapping a little: with a fade in on the top one, one appears over the other.

**If what is on top continues after what is underneath ends**, the film gets longer and that part is shown over black.

**Green screen.** If the top video was recorded in front of a green or blue background, give it the **Remove a green or blue
background** effect and, under **Send to back**, choose **The video underneath**: where the color was, you see what is below.

The viewer shows the top video as the file is. Its effects (color, crop, removed background) and the final framing are seen with
**preview** (**P** key) and when exporting.

**A project with one video on top of another can't be opened in Moviola 1.7 or earlier**, and one with a black stretch on the main
track, in 2.0 or earlier (they warn that it comes from another version). The others still open.

---

## 7. Removing all the silences at once

![Cutting silences](manual/06-silencios.png)

Ideal for classes, interviews or social media videos: it removes the pauses without your having to look for them by hand.

1. Press **Silences…**
2. Adjust:
   - **It's silence below**: how low the sound has to be to count as silence, in **dB** (decibels, the unit of volume: −35 dB is fairly
     quiet, −50 dB is almost nothing).
   - **Lasts at least**: pauses shorter than this are kept, because they are part of natural speech.
   - **Leave as margin**: a little air before and after each cut, so it doesn't sound “bitten off”.
3. **Find silences** shows how many it found, how much they add up to and how the video would end up, without changing anything yet.
4. **Cut the N silences** (the button says how many) removes them all together. Video, audio and music stay in sync, and a single
   **Ctrl + Z** brings them back.

If there is a video placed on top of another, nothing is cut where that video is sounding, even if nobody is talking underneath. Music
doesn't count.

---

## 8. Finding scenes and making YouTube chapters

Press **Scenes…** in the tool strip. Moviola looks for:

- **scene changes** (where the shot changes suddenly),
- **black stretches**,
- **frozen stretches** (the picture doesn't move).

**Search** finds them; then you can **Cut at the changes**, **Remove the black stretches** or **Remove the frozen stretches**. A single
**Undo** brings everything back.

**YouTube chapters.** In the same dialog, Moviola builds the text to paste into the video description (“0:00 …”, “1:23 …”), and YouTube
divides the bar into named parts.

- It cuts at **the scene changes** or at **the pauses in what is said** (the latter if the video already has subtitles).
- You choose how long **each chapter lasts at least**. If YouTube isn't going to show them (it requires at least three, of ten seconds
  or more), it tells you.
- Each chapter's title comes from the first thing said in it, or “Part N”. Correct it and press **Copy the chapters**.

---

## 9. Adding subtitles (and translating them)

![Subtitles](manual/03-subtitulos.png)

Moviola listens to the voice and writes the subtitles with **whisper**, a speech recognition program that runs **on your computer**.
Nothing is sent to the internet.

1. Press **Subtitles…** (it appears when there is a video: with audio only there is no picture to show them on).
2. Choose the **Language** and how many **Letters per line** you want (fewer letters = shorter lines, better for phones).
3. Press **Transcribe**. The first time it takes a bit longer because it loads the model. Progress is shown.
4. Check the list: each line has its start and end time. Correct what is needed, delete with ✕ or add one with **Add a line here** (at
   the playhead). The ▸ button plays it.
5. Choose **How they look**: font, size, color, outline, dark background, all caps, position and distance from the edge. With
   **Highlight the word being said** you get the **karaoke** effect, very common on social media.

When exporting you can **burn them in** (they are drawn onto the picture, for social media) or save them separately as an **.srt** or
**.vtt** file (the format accepted by YouTube and video players, so they can be turned on or off).

Subtitles are transcribed from track **A1** (the video's voice), as the edit stands. Where A1 has nothing, the voice of the video on
top is transcribed. If you cut something afterwards, Moviola warns that you should transcribe again.

**Translating subtitles, without internet.** In the same dialog, choose from which language to which and press **Translate the lines**.
Moviola translates whole sentences and leaves the timing as it was. Out of the box it translates between Spanish and English. **Ctrl +
Z** goes back to the original. Translated lines no longer have karaoke.

> If **Transcribe** or **Translate** appear greyed out, the tool is missing. Run the installer again, which offers it (on Linux,
> `moviola-componentes`). The **i** button (About) shows which tools Moviola found.

---

## 10. Editing by deleting words

![Editing by text](manual/04-texto.png)

It's the fastest way to edit a talk: the video becomes text and **you cut it by deleting words**.

1. Press **By text…** (if there is no transcription yet, it offers to make one).
2. Select words: one click, **Shift + click** for a range, or by dragging.
3. Press the **Delete** key (or **Delete** button): video, audio, music and subtitles are cut at that place. **Ctrl + Z** undoes it.

Also:

- **Filler words**: finds the “uh”, “um” and similar expressions. **Mark them in the text** selects them all so you can delete them
  together.
- **Long pauses**: the ‖ marks with a number show how long each silence lasts. **Shorten them** shrinks them all at once, except those
  with a video on top that is sounding.
- **Double click** on a word to correct it (it changes the subtitle, not the audio).
- **Space** (or **▶ Listen**) plays from the selected word.

---

## 11. Correcting light and color

Select a clip with one click and open the **Effects** tab. Choose an effect from the list and press **Add**. Each effect has its own
card with controls: the checkbox turns it on or off without losing the values, the ↑ ↓ arrows change the order and ✕ removes it.

| Effect | What it does |
|---|---|
| Brightness, contrast and saturation | Corrects light and color (you see it in the viewer as you move it) |
| Color temperature | Warmer (orange) or cooler (bluish) |
| Light curves | Lightens or darkens shadows and highlights separately |
| Color LUT (.cube) | Applies a color “look” saved in a file (many color packs include them) |
| Reduce image noise | Cleans the grain of low-light shots |
| Sharpen or soften | Makes details stand out more, or softens them |
| **Upscale (AI)** | Enlarges the picture two, three or four times and recovers detail: for a small or old video |
| Stabilize | Calms the shake of a handheld shot |
| Rotate, Flip | Turns in 90° steps or mirrors |
| Crop edges | Removes black bars or something that sneaked in at the edge |
| Fix lens distortion | Straightens the curved lines of a wide angle |
| Straighten the horizon | Rotates the picture a little and enlarges it so no black corners are left |
| Slow zoom | Moves the picture closer or further little by little, as in documentaries |

**Upscale (AI)** uses the graphics card. With the setting for footage it gives the best result and is slow; the one for drawings or
animation is about 25 times faster.

**Scopes.** To correct color precisely, press **Scopes** in the tool strip. A panel opens with the **Waveform** (the light in each part
of the picture), the **Vectorscope** (how much color there is and of what hue) and the **Histogram** (how many dark, medium and light
points there are). They show the frame on screen, with the effects applied, and update as you move the playhead.

> What the viewer shows while you edit is **approximate** for some effects, and others can't be seen or heard (each one's card tells
> you). To see and hear them there is **Preview**, just below. The exported file is always the exact result.

**Preview.** To see the real result without exporting everything, press **preview** (or the **P** key) at the top, next to **Export…**.
Moviola builds about 5 seconds from where the playhead is with the same exporter it uses at the end, so you see effects, transitions,
fades and subtitles as they will come out. It is shown at reduced quality and the stretch loops; **Watch again** goes back to the start.
It saves no file and can be cancelled while it is being built. If you are near the end, it shows the last 5 seconds. In an **audio-only** project it
is there too: it builds about 10 seconds and plays them, so you can hear the effects before exporting. If the stretch has artificial intelligence effects (AI slow motion, blurring faces or objects, removing the
background, cleaning the voice, separating voice and music), before starting it tells you how long it may take and you can cancel; the
time is approximate and adjusts to how long your computer takes. **“Upscale (AI)” is not included in the sample** (at that size it is
barely noticeable and would take very long): the dialog tells you so, the effect stays in your project and is applied on export. The
preview does not apply “Normalize the volume”, because that requires measuring the whole video: the volume of the sample may not be
that of the final file.

---

## 12. Adding a logo or a title

![The Logo or image on top effect](manual/05-logo.png)

**A logo or a watermark:**

1. Select the clip, **Effects** tab, add **Logo or image on top** and press **Choose…** to find the image. A `.png` with a
   **transparent background** works best: only the drawing is seen, with no box.
2. **Place it**: choose one of the nine positions in the list, or **drag the logo with the mouse in the viewer** and drop it wherever
   you like.
3. Adjust the **Size** (in % of the video width), the **Opacity** (less opacity = soft watermark) and the **Margin**.
4. If you want it to appear only for a while, use **Appears at** and the disappear time (in seconds from the start of the clip; 0 =
   until the end). **Use where the red line is** takes the playhead time.

**A title or some text:** add **Text or title**, write it and choose font, color, position and during which part of the clip it appears.

**An animation (a sticker, an arrow, a moving sign):** add **Animation on top** and press **Choose…** to find a **Lottie** file
(`.json`). Lottie is the most common format for lightweight animations; sites such as LottieFiles have a great many to download (check
each one's license): when downloading, choose **Lottie JSON**.

- It is placed like the logo: one of the nine positions or **by dragging it in the viewer**, with its **Size**, **Opacity**, **Margin**
  and the stretch in which it appears. Position, size and opacity can be animated with keyframes
  ([chapter 13](#13-making-a-setting-change-over-time)).
- **Repeat while it's visible** (checked by default) starts it again each time it ends. Unchecked, it plays once and stays still on its
  last frame.
- It starts when it appears (**Appears at**) and runs at its own speed, even if you change the clip's speed.
- **Stick to an object** makes it follow something that moves in the video (a ball, a face, a car), just like the logo: see “Blur an
  object” in [chapter 14](#14-covering-faces-or-objects-and-changing-the-background).
- The first time you export, or look at the **preview**, Moviola **prepares** it: it draws its frames at the size of that video
  (“Preparing the animation…”). It takes a few seconds and is kept for next time.

Moviola draws animations that carry everything inside the file. It doesn't open those that use **expressions** (After Effects
programs), those that need images or fonts not included in the `.json`, or `.lottie` packages: when one can't be used, it says why. If
it has sound, only the picture is used. Very long ones are drawn skipping frames, and on the phone the limit is lower. The project
stores where the `.json` is, not the animation: if you move or delete it, it warns that it can't find it. **A project with an animation
can't be opened in Moviola 1.6 or earlier** (it warns that it comes from another version).

**Another background with green screen:** **Remove a green or blue background** makes a plain-colored background transparent and puts
another one behind (a color, an image or, if the clip is [placed on top of another](#putting-one-video-on-top-of-another), the video
underneath). This technique is called **chroma key**. Check the result with **Preview** (**P** key): if a tint of the backdrop color
remains, raise **How similar** little by little; if clothes start to disappear, lower it. A plain, well-lit backdrop works better, and
it's best not to wear that color. To remove the background **without** a green screen, see
[chapter 14](#14-covering-faces-or-objects-and-changing-the-background).

---

## 13. Making a setting change over time

Some settings can be **animated**: the logo crossing the screen, the picture getting lighter little by little, the music going down at
a precise moment. You can animate the position, size and opacity of the logo and of a
[video placed on top of another](#putting-one-video-on-top-of-another); brightness, contrast and saturation; and the volume of audio
clips.

Under each setting that can be animated there are the **◀ ◆ ▶** buttons:

1. Take the red line to a place, set the value you want and press **◆**: that is a **keyframe**.
2. Take the red line further on, set another value and press **◆** again.
3. Between the two keyframes, Moviola moves gradually from one value to the other.

- **◀** and **▶** jump from one keyframe to another. Pressing **◆** on a keyframe removes it. **No keyframes** goes back to the fixed
  value.
- With the logo animated, **dragging it in the viewer** sets a keyframe at that place.
- Keyframes stay attached to that moment of the video: if you cut or speed up the clip, they stay in place.

**How it goes from one keyframe to the next:** with the red line on a keyframe that has another after it, a list appears next to **◆**
to choose it.

| Curve | What it does |
|---|---|
| **Straight** | Always changes at the same pace. The usual one |
| **Ease in** | Starts slowly and gathers speed |
| **Ease out** | Starts fast and arrives slowly |
| **Ease in and out** | Slow at the start and on arrival; the closest thing to a camera movement |
| **Spring** | Gets there quickly, overshoots a little and comes back. Good for making a logo or text “bounce” as it appears |

The curve belongs to the keyframe the change **leaves from** and applies up to the next keyframe. The spring never goes past the
setting's limit (opacity doesn't go over 100%). With “preview” (**P** key) you see the real movement.

**A project with curves can't be opened in Moviola 1.5 or earlier** (it warns that it comes from another version). Projects without
curves still open in earlier versions, and so does a project from which you remove all curves.

**Seeing and moving keyframes:** press the **▸ triangle** that appears at the bottom left of the clip. A row opens underneath for each
animated setting, with the value curve and one diamond per keyframe.

- **Drag a diamond** to move the keyframe.
- **One click** on the diamond takes the red line to that keyframe; there you change its value in the panel.
- With the diamond selected, the **arrows** move it one frame at a time (with **Shift**, ten) and **Delete** removes it.

---

## 14. Covering faces or objects, and changing the background

These effects use artificial intelligence that runs **on your computer**. If the installer didn't download them, the effect card says
what is missing.

**Blur faces** (video effect). Finds the faces in each frame and covers them with a blurred, pixelated or black oval: to publish a
video without showing who appears. A face that the detector loses for an instant stays covered. **See the faces in this frame** shows,
before exporting, which faces it finds.

**Blur an object** (video effect). Covers something you mark (a license plate, a sign, a person) and tracks it through the whole clip:

1. Add the effect and press **Mark a new one in the viewer…**
2. Click the object (with **Shift**, on what is **not** it). Moviola paints it so you can see what it is going to track.
3. **Track it through the whole clip** finds it frame by frame, in the background. It can be cancelled.

You choose whether it is blurred, pixelated or covered in black, with a rectangle or an oval. The object is saved in the project: with
**Stick to an object**, in the logo effect or the animation effect, the logo or animation goes with it when it moves.

**Remove the background (AI)** (video effect). Separates the person from the background **without a green screen** and puts behind
them the same background blurred, a plain color or an image. **See how it looks in this frame** shows it before exporting.

**Follow the person** (on export). If you turn a horizontal video into vertical, the crop moves smoothly after the faces instead of
staying fixed in the center. See [chapter 19](#19-exporting-saving-the-finished-video).

---

## 15. Improving the sound

Select an audio clip (or the video, for its sound) and in the **Effects** tab look for **Audio effects**.

| Effect | What it does |
|---|---|
| **Clean the voice (AI)** | Removes background noise and keeps the voice, even with changing noises: traffic, people, wind |
| **Separate voice and music (AI)** | Keeps only the voice, only the music, or lowers one of the two. With the voice at 0 you get a karaoke track |
| Remove background noise | Lowers steady noise (hiss, fan, hum). If overdone, the voice sounds metallic |
| Remove lows / Remove highs | Cuts microphone thumps or hissing |
| Bass and treble | Like the tone control of a stereo |
| Equalizer | Seven areas of the sound, from 60 Hz to 12 kHz, each raised or lowered by up to 12 dB |
| Voice effects | Robot, alien, child, chipmunk, monster, tunnel or telephone, in one click. You hear them in “Preview” and on export |
| Remove clicks | Repairs short crackles |
| Reverb | As if it were sounding inside a place. **Length** sets the size: 0.5 s a small room, 1.8 s a hall, 4 s or more a church. **Amount**, how much is heard (on a voice, 15 to 30 is enough). Low **Brightness** is a place with curtains; high, one with tiles. The tail ends with the clip: if it gets cut off, lengthen the clip |
| Vinyl record | To sound like an old record: **Crackle** (pops and a knock on each turn), **Hiss** and **Age** (less bass and treble, almost mono and wavering pitch). With all three at 0, nothing changes |
| AM radio | To sound like medium-wave radio: thin, mono and squashed, with **Static** and **Fading signal** |
| Level the voice | Raises the quiet parts of a voice until they match the loud ones |
| Compressor | Narrows the difference between loud and soft |
| Noise gate | Silences whatever sounds below a level (noise between sentences) |
| Limiter | Stops the sound going over a ceiling, so it doesn't distort |
| Echo | Repeats the sound with a delay |
| Change pitch | Raises or lowers the pitch without changing the speed |
| Reversed | Plays the audio backwards |

For the voice of a talk recorded with noise, the most effective is usually **Clean the voice (AI)** followed by **Level the voice**. AI
effects take a bit longer on export.

When exporting, **Normalize the volume** leaves the video at the level social media use
([chapter 19](#19-exporting-saving-the-finished-video)).

---

## 16. Transitions, speed and slow motion

**Transition:** select the clip that comes **after** a cut; in the **Effects** tab, under *Transition*, choose the type (dissolve, fade
through black or white, slide, wipe, opening circle, pixelate, zoom in…) and the duration. The transition is built with a little bit of
spare picture on each side of the cut, so **it doesn't change the length of the video**. A video placed on top of another has two, on
entry and on exit ([chapter 6](#putting-one-video-on-top-of-another)).

**Speed** (**Clip** tab): from ¼× (four times slower) to 4× (four times faster).

- **Keep the audio pitch**: so the voice doesn't sound like a chipmunk or a monster.
- **Slow motion**: below 1×, you choose how the missing frames are filled:
  - **Repeat frames**: the fastest, looks jerky.
  - **Invent frames (fast)**: smoother.
  - **Invent frames with AI (better, slow)**: the cleanest, especially with fast movement.
- **Reversed**: plays the clip backwards.
- **Repeat this clip**: copies it several times in a row.

On a clip of the main film, changing the speed or repeating it moves everything that follows. On a free clip (the music, a
[video placed on top](#putting-one-video-on-top-of-another)) its length changes in place and nothing else moves; if lengthening it
would overlap the next one on its track, Moviola warns you and doesn't do it.

---

## 17. Editing an audio file

![An open audio file: the large waveform](manual/11-audio.png)

To trim a song, clean up a recording or put together a podcast. Enter with **Edit audio** (or **Audio** in the selector at the top). It
opens MP3, WAV, FLAC, M4A, AAC, OGG, Opus and others.

Instead of the viewer you will see the large **waveform** and the clock. From there:

- **Zoom into the waveform** to see detail: with **+** and **−** (below the waveform), with the mouse wheel (with **Shift** it scrolls
  sideways) or with the **+**, **−** and **0** (fit) keys. As you zoom in, Moviola recalculates the waveform of that stretch, so in an
  hours-long audio file you can get down to the shape of each cycle. On the phone, **pinch the waveform with two fingers**: spreading
  them zooms in, bringing them together zooms out and moving them together scrolls (what was between your fingers stays between your
  fingers). If the audio is **stereo**, the waveform is drawn in two lanes: left channel on top and right below (a mono one, in a single
  lane). Above the waveform there is a time ruler that changes with the zoom (minutes and seconds; milliseconds when you zoom in a
  lot). A small bar below the waveform shows which part you are viewing: tapping or dragging it takes you elsewhere. While playing, the
  waveform follows you by itself.
- **Effects on a range.** Mark a range with **In** and **Out** (or drag over the waveform with **Shift**) and, under **Marked range**,
  apply **Silence**, a **Fade in** or fade out (over the whole range), **Normalize** (raises or lowers the range until its peak reaches
  −1 dB), **Reverse** (plays backwards) or **Raise or lower (dB)**. Each one splits the audio at the edges of the range, changes only
  what is inside and is undone in a single step. Volume doesn't go over 400%.
- **Cut and arrange** just like a video: **Split**, **Delete**, **In** and **Out** marks, **Undo**
  ([chapter 5](#5-cutting-and-arranging)).
- **Remove silences** ([chapter 7](#7-removing-all-the-silences-at-once)).
- **Cut by deleting words** with **By text…** ([chapter 10](#10-editing-by-deleting-words)): the text helps you find what to remove.
- **Clean the voice** and the other audio effects ([chapter 15](#15-improving-the-sound)).
- **Add music or voices** with **Add audio…** ([chapter 6](#6-adding-videos-photos-music-and-voices)).

On **Export** you choose WAV, MP3, FLAC, M4A, Opus or OGG. Picture tools are disabled and there are no subtitles. You can't add videos
to a project that started from audio: for that, open the video first, or use **Create a project**.

---

## 18. Editing a photo

![Photos mode](manual/10-fotos.png)

Enter with **Edit a photo** or with **Photos** in the selector at the top, and open or drop a photo (JPG, PNG, TIFF, BMP, GIF, WebP,
and also iPhone HEIC and camera RAW). **The original is never modified**: a new file is always saved.

| Tab | What it does |
|---|---|
| **Light** | Exposure, contrast, highlights and shadows |
| **Color** | Temperature, tint, saturation, vibrance, black and white |
| **Detail** | Sharpness and vignette |
| **Background** | Removes the background with AI and leaves it transparent, a color, blurred or with another image |
| **Object** | You pick something by clicking it (or with a box) to keep only that, or to erase it |
| **Delete** | You paint over what you don't want (a person, a sign, a cable) and the AI fills in what was behind |
| **Layers** | Text, rectangles, ellipses and images on top of the photo |
| **Crop** | Social media proportions, rotate, mirror and straighten |
| **Resolution** | Enlarge the photo to two or four times with AI |
| **Batch** | Save your settings as a preset and apply them to a whole folder |

While you experiment: **Undo** (`Ctrl + Z`), **View original** (hold it down, or the **B** key) and **Reset**.

**Export…** saves as **JPG** (light) or **PNG** (lossless; it's the one that keeps transparency). You can reduce the size and enlarge
with AI, seeing a sample first. Camera data (model, date and **location**) is not saved unless you check the option to keep it. If you
don't choose another folder, the photo goes to **Aerografo**, inside your Pictures (on the phone, to **Moviola**).

**From video to photo and back.** With a video open, **Edit in Photos** takes the frame on screen to Photos mode (useful for a
thumbnail). And in Photos, **Use in the video** puts the retouched photo as a clip at the end of the edit.

> Removing backgrounds, erasing objects and upscaling use AI models. If any is missing, on Windows run the installer again and add it;
> on Linux, `moviola-componentes` in a terminal.

---

## 19. Exporting: saving the finished video

![Export](manual/07-exportar.png)

Editing in Moviola doesn't change your original files: the result is only built when you **export**. Press **Export…** (or **Ctrl +
E**).

- **Video**: **Original** (as it came), **Vertical 9:16** (Reels, TikTok, stories), **Horizontal 16:9** (YouTube) or **Square 1:1**. If
  the video doesn't have that shape, you choose **Crop**, **Keep bars** or **Follow the person** (the crop goes with whoever is
  talking).
- **File type**: **MP4 · H.264** is the most compatible and works for everything. There are also H.265 and AV1 (smaller, but some old
  devices can't open them), WebM, ProRes (to keep editing in professional programs), MKV and animated GIF (no sound, short). The
  **codec** is the way the video is compressed.
- **No re-encoding (cuts only, fast)**: if you only cut, with no effects or music, it copies the pieces as they are. It loses no
  quality and takes seconds. Each stretch may start a little before the cut (the dialog says how much); if it can't be used, it says
  why.
- **Quality**: **High**, **Balanced** or **Light** (smaller file: good for WhatsApp).
- **The audio only**: WAV, MP3, FLAC, M4A, Opus or OGG (for a podcast, for example).
- **Subtitles** (if the project has a picture): burn them onto the video and/or save them as `.srt` or `.vtt`.
- **Normalize the volume**: brings the volume to **−14 LUFS**, the level used by social media and platforms (LUFS measures volume the
  way a person hears it).
- **Save to** and **Name**: where it goes and what it is called. Moviola **never overwrites a file**: if it already exists, it numbers
  it (`-v1`, `-v2`…).

During the export you see the progress and can **Cancel** without leaving a half-made file. When it finishes, **Show in folder** opens
the file explorer with the file selected, and **Export another** goes back to the dialog.

---

## 20. Making many videos at once

A **preset** (a “recipe”) performs several steps in one go: cut silences, add subtitles, level the volume and export.

| Preset | For |
|---|---|
| Vertical reel | Vertical, with burned-in subtitles (Reels, TikTok, Shorts) |
| Horizontal YouTube | Horizontal, with a separate `.srt` file |
| Podcast (audio only) | Only the audio, in MP3 |
| Light WhatsApp | Small file, for sending |
| Class or talk | Horizontal, without long silences and with subtitles at the bottom: for training material |

- **With one video open:** **With a preset…**, at the top, next to *Export*. It is applied to a copy: your project doesn't change.
- **With many videos:** **Process several** on the start screen. Choose the files and the preset, press **Start** and Moviola does them
  one by one.

---

## 21. Saving the project to continue later

A **project** (`.moviola` file) stores your cuts, effects, subtitles and settings, **not the videos**: the videos stay where they were
and the project refers to them by name. If you move the whole folder (with the project and the videos inside), it finds them again; if
you move or delete a single video, the project warns that it can't find it.

- **Save** (**Ctrl + S**) and **Save as…** are at the top. *Save •* (with the dot) means there are unsaved changes.
- While you work, Moviola saves a **recovery copy** every so often. If it closes unexpectedly, the start screen offers to **Recover
  it**.
- Each time you save, the previous version is left as `.bak` next to it, just in case.
- If you are about to close or open something else with unsaved changes, it asks first: **Save and continue**, **Continue without
  saving** or **Back**.

> For security, Moviola doesn't open projects located in a network folder (`\\server\...`). Copy them to your PC first. The same goes
> for an effect's file (a logo, a LUT, a background image, an animation): if it is in a network folder, copy it to your PC and choose
> it again in the effect.

---

## 22. Making a video from photos

To make a video from photos of a trip, an event or a camp, without cutting anything.

1. On the start screen, **Video from photos**, and choose the photos (several can be selected with `Ctrl` or `Shift`). They go in the
   order you chose them; you can move them later on the timeline. You can also mix **videos** in among the photos: they go in whole and
   with their sound.
2. Choose:
   - **Format**: horizontal 16:9 (YouTube), vertical 9:16 (reels and stories), square, or that of the first photo.
   - **Each photo lasts**: from 1 to 15 seconds.
   - **What's left over on the sides**: a vertical photo in a horizontal video leaves two strips. They are filled with the same photo
     blurred, or with black.
   - **Between one clip and the next**: dissolve, fade to black or straight cut. It goes between two consecutive photos.
   - **Slow zoom on each photo**: it moves closer or further little by little, as in documentaries.
3. **Build the video**. Moviola prepares each photo and opens the result like any project.

Each photo becomes a clip: you lengthen it by pulling the edge, give it effects and add music from **Files**. Phone photos that come
“lying down” are straightened automatically.

A single photo that you open with **Open…** or drag onto the window goes to **Photos** mode ([chapter 18](#18-editing-a-photo)).

---

## 23. Downloading a video from YouTube

![Download from YouTube](manual/08-youtube.png)

For videos that are **yours**, **freely distributable** or under a license that allows their use. Moviola doesn't get around any
protection: if YouTube doesn't allow a video to be downloaded, it tells you why and nothing else happens.

1. **Download from YouTube** (on the start screen or in the **Files** tab).
2. Paste the video address.
3. Choose **MP4 video** or **MP3 audio only**.
4. Choose the **Video quality**, check **I have the right to use this video** and press **Download the video**.

It is saved in your videos folder, in *Moviola descargas*. When it finishes you can **Edit it**, **Add it to the project** or **Show in
folder**.

---

## 24. Letting the graphics card do the heavy work

Some graphics cards (**GPU**) encode video much faster than the processor (**CPU**). Moviola can use those from **NVIDIA**, **AMD** and
**Intel**, plus generic routes that work with almost any card (Direct3D 12 and Media Foundation on Windows, VA-API on Linux, Vulkan on
both).

At the top right, the **Acceleration** button says what it is using. Pressing it:

- **Automatic** (recommended): Moviola **actually tests** what your PC can do and uses the card only if it works and is worth it.
- **GPU** or **CPU**: to force one.
- **Check again**: repeats the test (for example, after updating the card's driver).

If the card fails in the middle of an export, Moviola carries on with the processor without you having to do anything.

> On Linux, NVIDIA cards need the proprietary driver (on Mint, *Driver Manager*). Intel and AMD work with the free drivers already
> included.

---

## 25. Moviola on your phone (Android)

It runs on Android 7 or newer, **on 64-bit phones** (almost all from 2019 onwards). 32-bit ones are not supported: if yours is one of
those, Android says “not compatible” when installing and there is nothing else to do. It is an app (APK) that you download from the
[latest release page](https://github.com/diego-bertelli/moviola/releases/latest) and install by hand: when you open it, Android asks
for permission to install from that source. Some phones also ask you to relax a security setting: once installed, turn it back on,
Moviola works just the same. It starts in the phone's language, which can be changed on the start screen.

**The permission, before anything else.** The first time, Android asks whether Moviola can see your photos, videos, music and audio.
Choose **Allow** or **Allow all**, **not** “Only some”. Otherwise, when looking for a file the folders look **empty**. It can be changed
later in *Settings → Apps → Moviola → Permissions*.

**How it differs from the computer:**

- Files are chosen with its own picker, which goes through the phone's folders. Photos and videos are shown with a **thumbnail**,
  newest first; the **Newest first** button switches them to name order. Besides Camera, Videos, Downloads, Music, Pictures and
  Documents, **Phone storage** shows everything else (screenshots, things from WhatsApp and other apps) and, if there is one, the **SD
  card**. You can open files from those; to save, only the usual ones.
- If the file doesn't appear (it is in the cloud or in another app, or it is a `.moviola` project you brought from the computer), press
  **Look in another app…** in the picker: Android's own picker opens. Whatever needs to be copied ends up in **Received** (projects, in
  *Documents/Moviola*).
- From the gallery or a file manager, **Share** or **Open with** → Moviola opens that video, audio or photo.
- On the timeline, **two fingers** zoom in and out (besides the − and + buttons).
- [One video on top of another](#putting-one-video-on-top-of-another): on the phone you build **one** track above the main one, not
  two. A project made on the computer with two tracks on top opens, edits and exports the same; during playback, only the topmost one
  moves in the viewer (the other appears still). You don't change lines by dragging with your finger: use the **▲ Move on top**, **▼
  Move to the main track**, **▲ Move up a track** and **▼ Move down a track** buttons in the **Clip** tab.
- To see what you exported, press **View**: it opens with whatever player or viewer you have. It also appears in the gallery.
- **HEIC** and **RAW** photos are decoded by the phone itself (Android 9 or newer is needed). Of the RAW formats it opens DNG and those
  that phone understands, with the phone's processing. HEIC photos don't keep camera data (date, model).
- Subtitles use a small model, so it **makes more mistakes**: check them. For English or another language, choose the **Language**
  before transcribing. In **Subtitles → change the model** you can download a better one: **Medium** (about 490 MB) or **Large** (about
  570 MB, the one the computer uses; for phones with plenty of memory). They make fewer mistakes and take longer. They are large files:
  download them over wifi. If the download is interrupted, **Resume download** continues it. The best one you have is always used;
  deleting it goes back to the previous one.
- While transcribing or exporting, Moviola keeps the processor awake even if you turn the screen off. It uses more battery.
- Exporting uses the processor, unless you choose **Acceleration → GPU**: on phones that allow it, Moviola exports in H.264 (and H.265,
  if the phone can) with the **phone's own encoder**, much faster (on a Poco X7, one minute in under 20 seconds, against about 40 with
  the processor). It tests it at startup, and the *Acceleration* panel says whether it works on yours. Exporting to **WebM** takes a
  lot longer than H.264, and the phone doesn't export **AV1** yet: the app only offers the formats it can make.
- **AI features are downloaded separately**, one by one, from **About Moviola → Download AI features…** (or by tapping the notice of the
  missing feature): covering or blurring faces, removing a video's background, tracking an object (and in Photos, selecting an object),
  separating voice from music, and in Photos removing a photo's background and erasing. They are downloaded once and then work without
  internet. They run on the phone's processor: the heaviest ones (separating the voice, erasing in Photos, removing the background of a
  long video) can take very long and heat it up.
- **Clean the voice** comes inside the app (it isn't downloaded separately), in the versions that include it: if on using it you get the
  answer that it isn't in the phone version yet, that version doesn't include it.

**What doesn't work on the phone yet** (it answers that it isn't in the phone version yet): translating subtitles, and upscaling, AI
slow motion and enlarging in Photos.

---

## 26. Keyboard shortcuts

| Key | Action |
|---|---|
| Space | Play / pause |
| ← / → | One frame back / forward |
| Shift + ← / → | One second back / forward |
| Home / End | Start / end |
| ↑ / ↓ | Go to the start of the previous / next cut (the clips on the timeline) |
| J / K / L | One second back / pause / play |
| I / O | Mark in / out |
| Esc | Clear marks, cancel a drag or go back to the project |
| S | Split at the playhead |
| Delete | Delete the selected clip, marked range, selected words or selected keyframe; close the selected black stretch |
| Shift + Delete | Remove the selected clip, or marked range, and leave its place black |
| Ctrl + Z / Ctrl + Y | Undo / redo |
| Ctrl + S | Save the project |
| Ctrl + E | Export |
| P | Preview: a few seconds from the playhead, as they will come out |
| M | Add or remove a beat mark at the playhead (with a clip with sound selected) |
| Ctrl + wheel, + / − / 0 | Timeline zoom |
| Alt (while dragging) | Turn snap off for a moment |
| F1 | About Moviola |

In the **file picker**: arrows, Home and End to move; Enter opens; Backspace or Alt + ↑ go up a folder; typing the first letters jumps
to a name; Ctrl + A selects all files; Esc cancels.

---

## 27. Common problems

**Does Moviola send anything to the internet?**
No. Everything is processed on your computer. It only connects if you ask it to download a video from YouTube or check for a new
version (or if you accepted that it tell you when there is one), and the installer, to download the tools you chose. On the phone, also
if you ask it to download a model.

**Does it cost anything? Does it add a watermark?**
No and no. It is free software ([see below](#about-moviola)).

**The installer seems to be stuck.**
At the end it checks that Moviola starts, and the first time the antivirus scans the new files: it can take a couple of minutes. Wait.
If more than five have passed, the installer carries on by itself and tells you. The installation log is in
`%TEMP%\moviola-instalacion.log`.

**Moviola opened in the browser and not in its own window.**
This happens if the Windows component that draws the window (WebView2) is missing. Moviola opens anyway, as a separate Chrome or Edge
window, and works the same. To get its own window, run the installer again: it offers to install WebView2.

**On the phone the folders look empty.**
The permission is missing, or “Only some” was chosen. See [chapter 25](#25-moviola-on-your-phone-android).

**The video is visible but can't be played.**
It is a format the window doesn't play directly. Wait for the *Preparing playback* bar to finish. Meanwhile you can move frame by
frame.

**An effect doesn't show in the viewer.**
Some effects are only seen in the exported file (the card says so). Export with *Light* quality to test quickly, or use the *See… in
this frame* buttons that AI effects have.

**A button or effect says something is missing.**
The tool it uses is missing (whisper, an AI model). Run the installer again and choose to add it (on Linux, `moviola-componentes`).
**About** (the **i** at the top, or **F1**) shows what Moviola found.

![About Moviola: which tools it found on the computer](manual/09-acerca.png)

**Exporting with the graphics card failed.**
Moviola carries on by itself with the processor. If it always happens, choose **CPU** in the **Acceleration** button or press **Check
again**.

**On Linux, it doesn't export and mentions FFmpeg.**
Your system has an FFmpeg older than 6 (for example, Linux Mint 21). Mint 22, Ubuntu 24.04 or newer is needed.

**Moviola closed unexpectedly.**
When you open it again, the start screen offers to **Recover it**. If something fails, Moviola leaves an `ultimo-error.log` file with
the details: if you send it to us, it helps us fix it.

**I found a bug or thought of an improvement.**
Tell us! At https://github.com/diego-bertelli/moviola/issues you can open an issue (you need a free GitHub account).

---

## Strange words, explained

| Word | What it means |
|---|---|
| **Clip** | A piece of video or audio on the timeline |
| **Track** | A row of the timeline (V1 = video, A1 = its sound, A2… = extra audio; Video 2 and Video 3 = videos placed on top) |
| **Frame / fps** | Each picture of the video / how many pictures per second |
| **Keyframe** | A value fixed at a moment; between two keyframes, the setting changes gradually |
| **Codec** | The way video or audio is compressed (H.264, H.265, AV1, AAC, MP3…) |
| **Export** | Building the final file with all the changes |
| **Re-encode** | Compressing the video again on export; without re-encoding, the pieces are copied as they are |
| **Proxy** | A light copy used only for viewing while you edit |
| **Preset** | A recipe that performs several steps in one go |
| **dB (decibel)** | The unit of volume |
| **LUFS** | Volume as a person perceives it; social media ask for −14 |
| **Ducking** | Lowering the music automatically when someone talks |
| **Beat / BPM** | Each pulse of a piece of music / how many beats per minute |
| **Chroma key** | Removing a green or blue background and replacing it |
| **LUT** | A file with a color “look” ready to apply |
| **Lottie** | A format for lightweight animations, made with drawings rather than video: a `.json` file |
| **Burning in subtitles** | Drawing them onto the picture (they can't be turned off) |
| **.srt / .vtt** | Separate subtitle files, which can be turned on or off in the player |
| **GPU / CPU** | The graphics card / the processor |
| **AI (artificial intelligence)** | Programs trained with many examples; in Moviola they run on your PC, without internet |
| **whisper** | The free program that turns voice into text |
| **FFmpeg** | The free engine that reads, processes and writes video; Moviola is built on it |

---

## About Moviola

Moviola is **free software** under the **GNU GPL v3 or later** license: you can use it for whatever you like, see how it is made,
change it and share it, as long as what you share remains free. It is distributed **without any warranty**.

It was made by Diego Bertelli and Claude (Anthropic). Other free programs work underneath: FFmpeg, PyAV, pywebview, Pillow, NumPy, ONNX
Runtime, Python, whisper.cpp, yt-dlp and Deno, and the AI models DeepFilterNet, Real-ESRGAN, RIFE, YuNet, RobustVideoMatting,
HT-Demucs, SAM 2 and Argos Translate. **About** shows the license of each one.
