# AGENTS.md

## 构建要求

- 若修改了 `ui/editor/src/*.js` 或 `ui/editor/package.json`，须先运行 `npm --prefix ui/editor run build` 重新打包。

## 代码与模块边界

- 保持纯 UI 层无业务逻辑，不引入任何外部网络/CDN 资源。
- `ui/editor/` 禁止引用 `appBridge`、`chromeRoot`、`overlayRoot`、`editorOverlay`、`window.qt`。
- 所有项目源码文件保持无代码注释。

## 选型原则

- 涉及工具链、测试、调试、可视化或新组件需求时，在编写自定义实现之前，必须先检查当前已安装依赖（如 Playwright、PyQt、Milkdown）是否自带官方能力，或是否有成熟现成库。
- 若存在现成方案，先向用户说明对比再动手，禁止直接手写临时替代方案。
