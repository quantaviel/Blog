'use strict';
const vscode = require('vscode');
const path = require('node:path');

class ScribuneSidebar {
    constructor(git, busy) {
        this.git = git;
        this.busy = busy;
        this.states = new Map();
        this.listeners = new Map();
        this.changed = new vscode.EventEmitter();
        this.onDidChangeTreeData = this.changed.event;
        const watch = repo => {
            this.listeners.set(repo, repo.state.onDidChange(() => this.changed.fire()));
            this.changed.fire();
        };
        git.repositories.forEach(watch);
        this.subscriptions = [git.onDidOpenRepository(watch), git.onDidCloseRepository(repo => {
            this.listeners.get(repo)?.dispose();
            this.listeners.delete(repo);
            this.states.delete(repo.rootUri.toString());
            this.changed.fire();
        })];
    }

    setState(repo, text) {
        this.states.set(repo.rootUri.toString(), text);
        this.changed.fire();
    }

    getTreeItem(item) { return item; }

    getChildren(item) {
        if (item) {
            const processing = this.busy.has(item.rootUri.toString());
            const upload = new vscode.TreeItem(processing ? '处理中…' : '一键上传');
            upload.iconPath = new vscode.ThemeIcon(processing ? 'loading~spin' : 'cloud-upload');
            upload.tooltip = '保存此仓库文件，自动生成提交消息、提交并推送';
            if (!processing) upload.command = { command: 'scribune.upload', title: '一键上传', arguments: [{ rootUri: item.rootUri }] };
            const create = new vscode.TreeItem('新建文章');
            create.iconPath = new vscode.ThemeIcon('new-file');
            create.tooltip = '输入标题和文章目录名，创建并打开 Markdown 文章';
            if (!processing) create.command = { command: 'scribune.newArticle', title: '新建文章', arguments: [{ rootUri: item.rootUri }] };
            const logs = new vscode.TreeItem('查看日志');
            logs.iconPath = new vscode.ThemeIcon('output');
            logs.command = { command: 'scribune.showOutput', title: '查看日志' };
            return [create, upload, logs];
        }
        return this.git.repositories.map(repo => {
            const node = new vscode.TreeItem(path.basename(repo.rootUri.fsPath), vscode.TreeItemCollapsibleState.Expanded);
            node.rootUri = repo.rootUri;
            node.id = repo.rootUri.toString();
            node.contextValue = 'scribuneRepository';
            node.iconPath = new vscode.ThemeIcon('repo');
            const state = this.states.get(node.id) || '就绪';
            node.description = `${repo.state.HEAD?.name || '未检出分支'} · ${state}`;
            node.tooltip = `${repo.rootUri.fsPath}\n${state}`;
            return node;
        });
    }

    dispose() {
        this.subscriptions.forEach(subscription => subscription.dispose());
        this.listeners.forEach(listener => listener.dispose());
        this.changed.dispose();
    }
}
module.exports = { ScribuneSidebar };
