from __future__ import annotations

import subprocess
import time
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from tracking_common.device_android import ActionRecord, DeviceInfo


class IOSDevice:
    def __init__(self, bundle_id: str = "", udid: str = "auto"):
        self.bundle_id = bundle_id
        self.udid = udid

    def _run(self, *args: str, timeout: int = 30) -> str:
        proc = subprocess.run(list(args), capture_output=True, text=True, timeout=timeout)
        if proc.returncode != 0:
            raise RuntimeError(proc.stderr.strip() or proc.stdout.strip() or "iOS 命令失败")
        return proc.stdout.strip()

    def list_devices(self) -> list[str]:
        try:
            output = self._run("xcrun", "xctrace", "list", "devices")
        except RuntimeError:
            try:
                output = self._run("idevice_id", "-l")
            except RuntimeError:
                return []
        devices: list[str] = []
        for line in output.splitlines():
            line = line.strip()
            if not line or line.startswith("=="):
                continue
            if "(" in line and ")" in line:
                udid = line.split("(")[-1].rstrip(")")
                devices.append(udid)
            elif len(line) >= 20:
                devices.append(line)
        return devices

    def ensure_connected(self) -> str:
        if self.udid and self.udid != "auto":
            return self.udid
        devices = self.list_devices()
        if not devices:
            raise RuntimeError("未检测到在线 iOS 设备，请连接真机或使用指定 udid")
        return devices[0]

    def get_device_info(self, device_id: str | None = None) -> DeviceInfo:
        device_id = device_id or self.ensure_connected()
        version = "unknown"
        if self.bundle_id:
            try:
                output = self._run(
                    "xcrun",
                    "simctl",
                    "get_app_container",
                    device_id,
                    self.bundle_id,
                )
                if output:
                    version = "simulator"
            except RuntimeError:
                version = "unknown"
        return DeviceInfo(platform="ios", device_id=device_id, app_version=version)

    def execute_manual_action(self, row_path: str, notes: str = "") -> ActionRecord:
        print(f"[iOS] 请按路径手动操作: {row_path}")
        if notes:
            print(f"[iOS] 操作数据: {notes}")
        triggered_at = datetime.now()
        time.sleep(0.2)
        return ActionRecord(tracking_id="", triggered_at=triggered_at, notes=notes)

    def execute_appium_action(
        self,
        *,
        appium_server: str,
        bundle_id: str,
        locator: dict[str, Any] | None = None,
        action: str = "click",
    ) -> ActionRecord:
        try:
            from appium import webdriver
            from appium.options.ios import XCUITestOptions
        except ImportError as exc:
            raise RuntimeError("未安装 Appium-Python-Client，请 pip install Appium-Python-Client") from exc

        device_id = self.ensure_connected()
        options = XCUITestOptions()
        options.platform_name = "iOS"
        options.udid = device_id
        options.bundle_id = bundle_id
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
