package com.example.vectortest;

import android.util.Log;

import de.robv.android.xposed.IXposedHookLoadPackage;
import de.robv.android.xposed.XC_MethodHook;
import de.robv.android.xposed.XposedBridge;
import de.robv.android.xposed.XposedHelpers;
import de.robv.android.xposed.callbacks.XC_LoadPackage;

public class Hook implements IXposedHookLoadPackage {
    @Override
    public void handleLoadPackage(XC_LoadPackage.LoadPackageParam lpparam) throws Throwable {
        Log.i("VECTOR_TEST", "handleLoadPackage " + lpparam.packageName);
        XposedBridge.log("VECTOR_TEST loaded in " + lpparam.packageName);
        if ("com.android.settings".equals(lpparam.packageName)) {
            XposedHelpers.findAndHookMethod(
                    "android.app.Activity",
                    lpparam.classLoader,
                    "onResume",
                    new XC_MethodHook() {
                        @Override
                        protected void afterHookedMethod(MethodHookParam<?> param) throws Throwable {
                            Log.i("VECTOR_TEST", "Activity.onResume hooked in settings");
                        }
                    });
        }
    }
}