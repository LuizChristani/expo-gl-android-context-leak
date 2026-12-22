# expo-gl (Android): every GLContext leaks after its GLView unmounts

`EXGLContextPrepare` in `expo-gl/android/src/main/cpp/EXGLJniApi.cpp` calls
`env->NewGlobalRef(glContext)` and nothing calls `DeleteGlobalRef`. The JNI global
reference keeps each `expo.modules.gl.GLContext` Java object reachable for the rest
of the process, after its `GLView` is gone.

Contexts created with `GLView.createContextAsync` and destroyed with
`GLView.destroyContextAsync` leak the same way.

## Reproduce

Requirements: Node and an Android emulator or device.

```sh
npm install
npx expo run:android
```

1. The app shows `Still in memory: 0` when it opens.
2. Press **Mount and unmount 20 GLViews**. Each `GLView` is unmounted after
   `onContextCreate` drew a frame, one at a time.
3. Wait for `Still in memory` to change from `counting...` to a number. Press the button
   again to run another 20.

**Expected:** 0 live `GLContext` instances once every `GLView` is unmounted.

**Actual:** one instance per mounted `GLView`, each a JNI global root.

The number on screen comes from a small local module (`modules/glcontext-counter`) that
runs a garbage collection and then counts the instances with `android.os.Debug`. It is
meant for debug builds only.

### Optional: check with a heap dump

With `adb` and Python 3, this counts the same objects from outside the app and also shows
how many are JNI global roots:

```sh
python3 count_glcontexts.py            # add -s <serial> if several devices are connected
```

It runs `am dumpheap -g` (garbage collection, then heap dump), counts the `GLContext`
instances in the dump and deletes the dump.

## Apply the fix

The fix wraps the global reference in a `shared_ptr` whose deleter calls
`DeleteGlobalRef`, so it is released when the native context is destroyed. If that
happens on a thread that is not attached to the JVM, the deleter attaches it for the call.

The published `expo-gl` ships a prebuilt AAR, so it has to be built from source.
Add this to `package.json`:

```json
"expo": {
  "autolinking": {
    "android": {
      "buildFromSource": ["expo-gl"]
    }
  }
}
```

Then patch and rebuild:

```sh
git apply expo-gl-fix.patch
npx expo run:android
```

## Results

Live `GLContext` instances (JNI global roots in parentheses):

| Build                             | Baseline | After 20 | After 40 |
| --------------------------------- | -------- | -------- | -------- |
| Published `expo-gl` 58.0.4        | 0 (0)    | 20 (20)  | 40 (40)  |
| Built from source, no patch       | 0 (0)    | 20 (20)  | 40 (40)  |
| Built from source, with the patch | 0 (0)    | 0 (0)    | 0 (0)    |

The clear color read back with `gl.readPixels` was `255,0,0,255` in all builds, and
the patched build logged no crash and no CheckJNI error.

Measured with `expo` 58.1.5, React Native 0.88.2, on an Android 16 (API 36) x86_64
emulator, using debug APKs with the JS bundle embedded.

The same app on SDK 59 (`expo` 59.0.6, `expo-gl` 59.0.0, React Native 0.89.1), after 20:
20 (20) with the published package and 0 (0) with the patch.

`createContextAsync` + `destroyContextAsync`, 20 and then 40 times (tested with a
temporary variant of `App.js`): 20 and 40 instances without the patch, 0 and 0 with it.

## Not covered by this patch

A `GLView` unmounted almost immediately, before `onContextCreate` fires, can still
leave its `GLContext` behind with the patch: 11 after 20 such unmounts and 20 after 40.
These are not JNI global roots. The heap dump shows them held by
`GLModule.mGLContextMap`: `GLContext.initialize` calls `saveContext` from the JS
thread even if `destroy()` already ran. This is a separate problem in the Java code.
