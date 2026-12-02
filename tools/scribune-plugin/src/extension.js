'use strict';
const vscode = require('vscode');
const path = require('node:path');
const { runScribune } = require('./client');
const { ScribuneSidebar } = require('./sidebar');

function contains(root, file) {
    const relative = path.relative(root, file);
    return relative === '' || (!relative.startsWith('..' + path.sep) && relative !== '..' && !path.isAbsolute(relative));
}

async function selectRepository(api, sourceControl) {
    if (sourceControl?.rootUri) {
        return api.repositories.find(repo => repo.rootUri.toString() === sourceControl.rootUri.toString());
    }
    const uri = vscode.window.activeTextEditor?.document.uri;
    const active = uri && api.getRepository(uri);
    if (active) return active;
    if (api.repositories.length === 1) return api.repositories[0];
    if (!api.repositories.length) throw new Error('当前窗口没有 Git 仓库，请先打开文章仓库。');
    const selected = await vscode.window.showQuickPick(api.repositories.map(repo => ({
        label: path.basename(repo.rootUri.fsPath), description: repo.rootUri.fsPath, repo
    })), { placeHolder: '选择文章所在的 Git 仓库' });
    return selected?.repo;
}

async function activate(context) {
    const extension = vscode.extensions.getExtension('vscode.git');
    const git = (await extension.activate()).getAPI(1);
    const output = vscode.window.createOutputChannel('Scribune');
    const executable = path.join(context.extensionPath, 'bin', process.platform === 'win32' ? 'scribune.exe' : 'scribune');
    const busy = new Set();
    const sidebar = new ScribuneSidebar(git, busy);
    context.subscriptions.push(sidebar, vscode.window.createTreeView('scribune.repositories', { treeDataProvider: sidebar }));
    const status = vscode.window.createStatusBarItem(vscode.StatusBarAlignment.Left, 20);
    status.text = '$(book) Scribune';
    status.tooltip = '打开 Scribune：新建文章与上传';
    status.command = 'workbench.view.extension.scribune';
    const updateStatus = () => git.repositories.length ? status.show() : status.hide();
    updateStatus();
    context.subscriptions.push(output, status, git.onDidOpenRepository(updateStatus), git.onDidCloseRepository(updateStatus));
    context.subscriptions.push(vscode.commands.registerCommand('scribune.showOutput', () => output.show()));

    async function runOperation(sourceControl, work) {
        if (!vscode.workspace.isTrusted) return;
        let repo;
        let key;
        let acquired = false;
        try {
            repo = await selectRepository(git, sourceControl);
            if (!repo) return;
            key = repo.rootUri.toString();
            if (busy.has(key)) {
                vscode.window.showInformationMessage('此仓库正在处理其他操作，请等待完成。');
                return;
            }
            busy.add(key);
            acquired = true;
            sidebar.changed.fire();
            await work(repo);
        } catch (error) {
            if (acquired) sidebar.setState(repo, '操作失败，请查看日志');
            output.appendLine(String(error));
            const detail = error.code === 'ENOENT' || error.code === 'EACCES'
                ? '内置 Scribune 缺失或不可执行，请重新安装当前平台的插件包。'
                : error.message.split('\n')[0];
            const choice = await vscode.window.showErrorMessage(`Scribune：${detail}`, '查看日志');
            if (choice) output.show();
        } finally {
            if (acquired) {
                busy.delete(key);
                sidebar.changed.fire();
            }
        }
    }

    context.subscriptions.push(vscode.commands.registerCommand('scribune.newArticle', sourceControl => runOperation(sourceControl, async repo => {
        const title = await vscode.window.showInputBox({
            title: 'Scribune：新建文章', prompt: '文章标题', ignoreFocusOut: true,
            validateInput: value => !value.trim() || /[\r\n]/.test(value) || value.trim().length > 200
                ? '请输入 1–200 字的单行标题' : undefined
        });
        if (title === undefined) return;
        const slug = await vscode.window.showInputBox({
            title: 'Scribune：新建文章', prompt: '文章目录名（用于网址，例如 binary-search）', ignoreFocusOut: true,
            validateInput: value => value.length > 80 || !/^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(value) || /^(con|prn|aux|nul|com[1-9]|lpt[1-9])$/.test(value)
                ? '使用小写英文、数字和连字符，最多 80 字符，不能使用系统保留名称' : undefined
        });
        if (slug === undefined) return;
        sidebar.setState(repo, '正在创建文章…');
        output.appendLine(`\n新建文章：${repo.rootUri.fsPath} / ${slug}`);
        const result = await runScribune(executable, repo.rootUri.fsPath,
            ['new', slug, '--title', title.trim()], ['created'], () => {}, text => output.append(text));
        const document = await vscode.workspace.openTextDocument(vscode.Uri.file(result.path));
        await vscode.window.showTextDocument(document, { preview: false });
        sidebar.setState(repo, `已创建 ${result.slug}`);
        await repo.status();
    })));

    context.subscriptions.push(vscode.commands.registerCommand('scribune.upload', sourceControl => runOperation(sourceControl, async repo => {
        let message;
        let committed = false;
        sidebar.setState(repo, '正在上传…');
        try {
            await vscode.window.withProgress({ location: vscode.ProgressLocation.Notification,
                title: `Scribune：上传 ${path.basename(repo.rootUri.fsPath)}`, cancellable: false }, async () => {
                for (const document of vscode.workspace.textDocuments) {
                    if (document.isDirty && document.uri.scheme === 'file' && contains(repo.rootUri.fsPath, document.uri.fsPath)) {
                        if (!await document.save()) throw new Error('文件保存失败，已停止上传。');
                    }
                }
                output.appendLine(`\n上传仓库：${repo.rootUri.fsPath}`);
                const result = await runScribune(executable, repo.rootUri.fsPath, ['upload'], ['uploaded', 'empty'], event => {
                    if (event.event === 'message') {
                        message = event.message;
                        repo.inputBox.value = message;
                    } else if (event.event === 'committed') {
                        committed = true;
                        if (repo.inputBox.value === message) repo.inputBox.value = '';
                    }
                }, text => output.append(text));
                sidebar.setState(repo, result.event === 'empty' ? '没有可上传的内容' : `已上传 ${result.sha.slice(0, 12)}`);
                await repo.status();
                vscode.window.showInformationMessage(result.event === 'empty' ? 'Scribune：没有可上传的内容。' :
                    `Scribune：已上传 ${result.sha.slice(0, 12)}，后续部署由 GitHub Actions 执行。`);
            });
        } finally {
            // Keep generated text after a rejected commit, clear only after commit succeeds.
            if (committed && repo.inputBox.value === message) repo.inputBox.value = '';
        }
    })));
    return { sidebar };
}
exports.activate = activate;
