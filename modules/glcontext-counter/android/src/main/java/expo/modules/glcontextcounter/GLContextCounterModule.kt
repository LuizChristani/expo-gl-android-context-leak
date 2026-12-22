package expo.modules.glcontextcounter

import android.os.Debug
import expo.modules.kotlin.modules.Module
import expo.modules.kotlin.modules.ModuleDefinition

class GLContextCounterModule : Module() {
  override fun definition() = ModuleDefinition {
    Name("GLContextCounter")

    AsyncFunction("countAsync") {
      Runtime.getRuntime().gc()
      System.runFinalization()
      Thread.sleep(200)
      Runtime.getRuntime().gc()
      countInstances(Class.forName("expo.modules.gl.GLContext")).toInt()
    }
  }

  // The method is hidden up to Android 16 (countInstancesOfClass) and public under a new name
  // from Android 17 (getInstanceCount), so it is looked up by reflection. Debugging only.
  private fun countInstances(cls: Class<*>): Long {
    val debug = Debug::class.java
    val result = runCatching {
      debug.getMethod("countInstancesOfClass", Class::class.java).invoke(null, cls)
    }.getOrElse {
      debug.getMethod("getInstanceCount", Class::class.java, Boolean::class.javaPrimitiveType)
        .invoke(null, cls, false)
    }
    return result as Long
  }
}
