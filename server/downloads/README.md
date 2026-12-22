# 安装分发下载目录

此目录用于放置解包后的安装分发文件，不提交大体积二进制。

建议结构：

```text
downloads/
├── deployer.zip
├── agent-setup.exe
├── full-installer.exe
├── update.zip
├── update/
│   ├── <COMPONENT_A>
│   ├── <COMPONENT_B>
│   ├── QtDependFiles_515.zip
│   └── ...
└── _volumes/
    ├── update.7z.001..010
    └── bundle.zip.001..006
```

生成方式：

```powershell
python scripts\prepare_install_distribution.py --volumes <分卷目录> --output server\downloads --7zr <7zr.exe> --deployer <deployer.zip>
python scripts\finalize_install_distribution.py --root server\downloads
```
