from __future__ import annotations

import subprocess
import time
from dataclasses import dataclass
from datetime import datetime
from typing import Any


@dataclass
class DeviceInfo:
    platform: str
    device_id: str
    app_version: str
    model: str = ""
    online: bool = True


@dataclass
class ActionRecord:
    tracking_id: str
    triggered_at: datetime
    notes: str = ""


class AndroidDevice:
    def __init__(self, adb_path: str = "adb", app_package: str = ""):
        self.adb_path = adb_path
        self.app_package = app_package

    def _run(self, *args: str, timeout: int = 30) -> str:
        cmd = [self.adb_path, *args]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        if proc.returncode != 0:
            raise RuntimeError(proc.stderr.strip() or proc.stdout.strip() or "adb 命令失败")
        return proc.stdout.strip()

    def list_devices(self) -> list[str]:
        output = self._run("devices")
        devices: list[str] = []
        for line in output.splitlines()[1:]:
            if "\tdevice" in line:
                devices.append(line.split("\t")[0].strip())
        return devices

    def ensure_connected(self) -> str:
        devices = self.list_devices()
        if not devices:
            raise RuntimeError("未检测到在线 Android 设备，请连接手机并开启 USB 调试")
        return devices[0]

    def get_device_info(self, device_id: str | None = None) -> DeviceInfo:
        device_id = device_id or self.ensure_connected()
        model = self._run("-s", device_id, "shell", "getprop", "ro.product.model")
        version = "unknown"
        if self.app_package:
            try:
                dumpsys = self._run("-s", device_id, "shell", "dumpsys", "package", self.app_package)
                for line in dumpsys.splitlines():
                    if "versionName=" in line:
                        version = line.split("versionName=")[-1].strip()
                        break
            except RuntimeError:
                version = "unknown"
        return DeviceInfo(platform="android", device_id=device_id, app_version=version, model=model)

    def execute_manual_action(self, row_path: str, notes: str = "") -> ActionRecord:
        """无 Appium 时：记录人工操作时间窗，由测试按路径手动触发。"""
        print(f"[Android] 请按路径手动操作: {row_path}")
        if notes:
            print(f"[Android] 操作数据: {notes}")
        triggered_at = datetime.now()
        time.sleep(0.2)
        return ActionRecord(tracking_id="", triggered_at=triggered_at, notes=notes)

    def execute_appium_action(
        self,
        *,
        appium_server: str,
        app_package: str,
        app_activity: str,
        locator: dict[str, Any] | None = None,
        action: str = "click",
    ) -> ActionRecord:
        try:
            from appium import webdriver
            from appium.options.android import UiAutomator2Options
        except ImportError as exc:
            raise RuntimeError("未安装 Appium-Python-Client，请 pip install Appium-Python-Client") from exc

        device_id = self.ensure_connected()
        options = UiAutomator2Options()
        options.platform_name = "Android"
        options.device_name = device_id
        options.udid = device_id
        options.app_package = app_package
        options.app_activity = app_activity
        options.no_reset = True

        driver = webdriver.Remote(appium_server, options=options)
        try:
            if locator and action == "click":
                strategy = locator.get("by", "accessibility id")
                value = locator.get("value")
                if not value:
                    raise ValueError("Appium locator 缺少 value")
                element = driver.find_element(strategy, value)
                triggered_at = datetime.now()
                element.click()
            else:
                triggered_at = datetime.now()
            return ActionRecord(tracking_id="", triggered_at=triggered_at)
        finally:
            driver.quit()
