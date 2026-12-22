import { requireNativeModule } from 'expo';
import { GLView } from 'expo-gl';
import { version } from 'expo-gl/package.json';
import { useEffect, useState } from 'react';
import { Button, StyleSheet, Text, View } from 'react-native';

const BATCH = 20;
// Local Android module in modules/glcontext-counter: runs a GC, then counts GLContext objects.
const counter = requireNativeModule('GLContextCounter');

export default function App() {
  const [mounted, setMounted] = useState(0);
  const [target, setTarget] = useState(0);
  const [alive, setAlive] = useState(null);
  const [pixel, setPixel] = useState('-');
  const running = mounted < target;
  const counting = running || alive === null;

  useEffect(() => {
    if (running) return;
    // Give the last GLView time to be torn down before counting.
    const timer = setTimeout(() => {
      counter.countAsync().then(setAlive, (error) => setAlive(error.message));
    }, 1000);
    return () => clearTimeout(timer);
  }, [running]);

  const onContextCreate = (gl) => {
    gl.clearColor(1, 0, 0, 1);
    gl.clear(gl.COLOR_BUFFER_BIT);
    const rgba = new Uint8Array(4);
    gl.readPixels(0, 0, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, rgba);
    setPixel(rgba.join(','));
    gl.flush();
    gl.endFrameEXP();
    // Leave the frame on screen for a moment, then unmount this GLView.
    setTimeout(() => setMounted((n) => n + 1), 100);
  };

  return (
    <View style={styles.container}>
      <Text>expo-gl {version}</Text>
      <Button
        title={`Mount and unmount ${BATCH} GLViews`}
        disabled={counting}
        onPress={() => {
          setAlive(null);
          setTarget((n) => n + BATCH);
        }}
      />
      <Text style={styles.big}>Mounted and unmounted: {mounted}</Text>
      <Text style={[styles.big, !counting && { color: alive === 0 ? 'green' : 'red' }]}>
        Still in memory: {counting ? 'counting...' : alive}
      </Text>
      <Text style={styles.expected}>Expected: 0</Text>
      <Text style={styles.small}>Last pixel (RGBA): {pixel}</Text>
      <View style={styles.gl}>
        {running && (
          <GLView key={mounted} style={styles.gl} onContextCreate={onContextCreate} />
        )}
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, alignItems: 'center', justifyContent: 'center', gap: 16 },
  big: { fontSize: 24, fontWeight: 'bold' },
  expected: { fontSize: 18 },
  small: { fontSize: 12, color: 'gray' },
  gl: { width: 100, height: 100 },
});
