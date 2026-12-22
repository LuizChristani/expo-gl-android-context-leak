import { GLView } from 'expo-gl';
import { useState } from 'react';
import { Button, StyleSheet, Text, View } from 'react-native';

const BATCH = 20;

export default function App() {
  const [mounted, setMounted] = useState(0);
  const [target, setTarget] = useState(0);
  const [pixel, setPixel] = useState('-');
  const running = mounted < target;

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
      <Button
        title={`Mount and unmount ${BATCH} GLViews`}
        disabled={running}
        onPress={() => setTarget((n) => n + BATCH)}
      />
      <Text>
        GLViews mounted and unmounted: {mounted}
        {target > 0 && !running ? ' - done' : ''}
      </Text>
      <Text>Last pixel (RGBA): {pixel}</Text>
      {running && <GLView key={mounted} style={styles.gl} onContextCreate={onContextCreate} />}
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, alignItems: 'center', justifyContent: 'center', gap: 16 },
  gl: { width: 100, height: 100 },
});
