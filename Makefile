SHELL := /bin/bash
.DEFAULT_GOAL := help

JAVA_HOME ?= $(shell \
	if [ -d "/Applications/Android Studio.app/Contents/jbr/Contents/Home" ]; then \
		echo "/Applications/Android Studio.app/Contents/jbr/Contents/Home"; \
	elif command -v /usr/libexec/java_home >/dev/null 2>&1; then \
		/usr/libexec/java_home -v 17 2>/dev/null || /usr/libexec/java_home 2>/dev/null || true; \
	fi)
ANDROID_HOME ?= $(shell \
	if [ -d "$$HOME/Library/Android/sdk" ]; then \
		echo "$$HOME/Library/Android/sdk"; \
	elif [ -d "$$HOME/Android/Sdk" ]; then \
		echo "$$HOME/Android/Sdk"; \
	fi)

GRADLE_ENV := $(if $(JAVA_HOME),JAVA_HOME="$(JAVA_HOME)",) $(if $(ANDROID_HOME),ANDROID_HOME="$(ANDROID_HOME)",)
GRADLE := $(GRADLE_ENV) ./gradlew --no-daemon
ADB := $(if $(ANDROID_HOME),$(ANDROID_HOME)/platform-tools/adb,adb)
DEBUG_APK := app/build/outputs/apk/debug/app-debug.apk
RELEASE_APK := app/build/outputs/apk/release/app-release.apk
DIST_DIR := .build/dist
BUMP ?= patch

.PHONY: help dev test check build package release-dry-run release

help: ## 显示可用命令与参数示例
	@echo "Maidong KTV 常用命令："
	@grep -E '^[a-zA-Z0-9_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  make %-18s %s\n", $$1, $$2}'
	@echo ""
	@echo "常用参数示例："
	@echo "  make dev TV=192.168.1.104      # 构建 DEV 版并安装到指定电视"
	@echo "  make release-dry-run           # 预演补丁版本（默认 BUMP=patch，如 3.0.4 -> 3.0.5）"
	@echo "  make release BUMP=patch        # 发补丁版（3.0.4 -> 3.0.5）"
	@echo "  make release BUMP=minor        # 发次版本（3.0.4 -> 3.1.0）"
	@echo "  make release BUMP=major        # 发大版本（3.0.4 -> 4.0.0）"
	@echo "  make release BUMP=3.2.0        # 发指定版本号"

dev: ## 构建带 DEV 图标的测试版 APK，若连接电视 ADB（可传 TV=IP）自动安装
	$(GRADLE) assembleDebug
	@if [ -n "$(TV)" ]; then \
		$(ADB) connect "$(TV):5555" >/dev/null 2>&1 || true; \
		$(ADB) -s "$(TV):5555" install -r "$(DEBUG_APK)"; \
	elif $(ADB) get-state >/dev/null 2>&1; then \
		$(ADB) install -r "$(DEBUG_APK)"; \
	else \
		echo "测试版 APK 已构建：$(DEBUG_APK)（未检测到已连接 ADB 设备，传 TV=<IP> 可自动安装）"; \
	fi

test: ## 运行单元测试与手机端 JS 语法检查
	node --check app/src/main/assets/mobile/app.js
	$(GRADLE) testDebugUnitTest

check: ## 运行公开内容隐私自检与全部测试
	python3 scripts/check-public-content.py
	$(MAKE) test

build: ## 构建 debug 测试版 APK
	$(GRADLE) assembleDebug

package: ## 构建已签名的 release 正式版 APK 与 SHA256（需设置 SIGNING_* 环境变量）
	@if [ -z "$$SIGNING_STORE_FILE" ] || [ ! -f "$$SIGNING_STORE_FILE" ] || \
	    [ -z "$$SIGNING_STORE_PASSWORD" ] || [ -z "$$SIGNING_KEY_ALIAS" ] || [ -z "$$SIGNING_KEY_PASSWORD" ]; then \
		echo "错误：请先完整设置 SIGNING_STORE_FILE / SIGNING_STORE_PASSWORD / SIGNING_KEY_ALIAS / SIGNING_KEY_PASSWORD" >&2; \
		exit 1; \
	fi
	$(GRADLE) assembleRelease
	@VERSION=$$(python3 -c 'import re,pathlib; print(re.search(r"versionName\s+\"([^\"]+)\"", pathlib.Path("app/build.gradle").read_text(encoding="utf-8")).group(1))'); \
	mkdir -p "$(DIST_DIR)"; \
	cp "$(RELEASE_APK)" "$(DIST_DIR)/maidong-ktv-$$VERSION-release.apk"; \
	cp LICENSE "$(DIST_DIR)/LICENSE"; \
	if command -v sha256sum >/dev/null 2>&1; then \
		(cd "$(DIST_DIR)" && sha256sum "maidong-ktv-$$VERSION-release.apk" > "maidong-ktv-$$VERSION-release.apk.sha256"); \
	else \
		(cd "$(DIST_DIR)" && shasum -a 256 "maidong-ktv-$$VERSION-release.apk" > "maidong-ktv-$$VERSION-release.apk.sha256"); \
	fi; \
	echo "已产出：$(DIST_DIR)/maidong-ktv-$$VERSION-release.apk"

release-dry-run: ## 发版预演（支持 BUMP=patch|minor|major|X.Y.Z，不改文件不推送）
	python3 scripts/release.py --bump "$(BUMP)" --dry-run

release: ## 正式发版：检查 -> 升级版本号 -> 确认后提交并推送 tag 触发 GitHub Release
	python3 scripts/release.py --bump "$(BUMP)"
