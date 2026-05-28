#!/usr/bin/env python3
import argparse
import json
import os
import sys
from datetime import datetime, timedelta

DATA_FILE = 'translation_data.json'
VALID_STATUSES = ['待翻译', '翻译中', '翻译完成', '审核中', '审核完成']
STATUS_ORDER = {status: idx for idx, status in enumerate(VALID_STATUSES)}


def init_data():
    if not os.path.exists(DATA_FILE):
        data = {
            'projects': {},
            'files': {},
            'next_project_id': 1,
            'next_file_id': 1
        }
        save_data(data)


def load_data():
    init_data()
    with open(DATA_FILE, 'r', encoding='utf-8') as f:
        return json.load(f)


def save_data(data):
    with open(DATA_FILE, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def generate_project_id(data):
    pid = data['next_project_id']
    data['next_project_id'] += 1
    return f'P{pid:04d}'


def generate_file_id(data):
    fid = data['next_file_id']
    data['next_file_id'] += 1
    return f'F{fid:04d}'


def add_project(args):
    data = load_data()
    project_id = generate_project_id(data)
    project = {
        'id': project_id,
        'name': args.name,
        'client': args.client,
        'lang_pair': args.lang_pair,
        'deadline': args.deadline,
        'created_at': datetime.now().strftime('%Y-%m-%d')
    }
    data['projects'][project_id] = project
    save_data(data)
    print(f'项目已创建: {project_id} - {args.name}')


def add_file(args):
    data = load_data()
    project_id = args.project_id
    
    if project_id not in data['projects']:
        print(f'错误: 项目 {project_id} 不存在')
        sys.exit(1)
    
    file_id = generate_file_id(data)
    file_info = {
        'id': file_id,
        'project_id': project_id,
        'filename': args.filename,
        'words': args.words,
        'translator': args.translator,
        'status': '待翻译',
        'created_at': datetime.now().strftime('%Y-%m-%d')
    }
    data['files'][file_id] = file_info
    save_data(data)
    print(f'文件已添加: {file_id} - {args.filename}')


def update_file(args):
    data = load_data()
    file_id = args.file_id
    
    if file_id not in data['files']:
        print(f'错误: 文件 {file_id} 不存在')
        sys.exit(1)
    
    if args.status not in VALID_STATUSES:
        print(f'错误: 状态必须是以下之一: {", ".join(VALID_STATUSES)}')
        sys.exit(1)
    
    current_status = data['files'][file_id]['status']
    if STATUS_ORDER[args.status] < STATUS_ORDER[current_status]:
        print(f'错误: 状态不能回退，当前状态是「{current_status}」，不能设置为「{args.status}」')
        print(f'合法流转顺序: {" → ".join(VALID_STATUSES)}')
        sys.exit(1)
    
    if args.status == current_status:
        print(f'文件状态未变化: {file_id} 已是「{args.status}」')
        return
    
    data['files'][file_id]['status'] = args.status
    save_data(data)
    print(f'文件状态已更新: {file_id} -> {args.status}')


def project_progress(args):
    data = load_data()
    project_id = args.project_id
    
    if project_id not in data['projects']:
        print(f'错误: 项目 {project_id} 不存在')
        sys.exit(1)
    
    project = data['projects'][project_id]
    project_files = [f for f in data['files'].values() if f['project_id'] == project_id]
    
    print(f'\n项目: {project["name"]} ({project["id"]})')
    print(f'客户: {project["client"]}')
    print(f'语言对: {project["lang_pair"]}')
    print(f'截止日期: {project["deadline"]}')
    print('-' * 60)
    
    if not project_files:
        print('该项目暂无文件')
        return
    
    total_words = sum(f['words'] for f in project_files)
    completed_words = sum(f['words'] for f in project_files if f['status'] == '审核完成')
    
    print(f'{"文件ID":<8} {"文件名":<20} {"字数":<8} {"翻译员":<8} {"状态":<10}')
    print('-' * 60)
    
    for f in project_files:
        print(f'{f["id"]:<8} {f["filename"]:<20} {f["words"]:<8} {f["translator"]:<8} {f["status"]:<10}')
    
    print('-' * 60)
    print(f'总字数: {total_words}')
    print(f'已审核完成字数: {completed_words}')
    if total_words == 0:
        print('词数未设置，无法计算加权进度')
    else:
        progress = (completed_words / total_words * 100)
        print(f'整体完成率: {progress:.1f}%')


def deadline_check(args):
    data = load_data()
    today = datetime.now().date()
    seven_days_later = today + timedelta(days=7)
    
    print(f'\n7天内到期且未完成的项目 (检查日期: {today})')
    print('=' * 80)
    
    pending_projects = []
    
    for project in data['projects'].values():
        deadline = datetime.strptime(project['deadline'], '%Y-%m-%d').date()
        
        if today <= deadline <= seven_days_later:
            project_files = [f for f in data['files'].values() if f['project_id'] == project['id']]
            total_words = sum(f['words'] for f in project_files) if project_files else 0
            completed_words = sum(f['words'] for f in project_files if f['status'] == '审核完成') if project_files else 0
            progress = (completed_words / total_words * 100) if total_words > 0 else 0
            
            if progress < 100:
                days_left = (deadline - today).days
                pending_projects.append({
                    'project': project,
                    'days_left': days_left,
                    'progress': progress
                })
    
    if not pending_projects:
        print('没有7天内到期且未完成的项目')
        return
    
    pending_projects.sort(key=lambda x: x['days_left'])
    
    print(f'{"项目ID":<8} {"项目名称":<20} {"客户":<12} {"截止日期":<12} {"剩余天数":<10} {"完成率":<10}')
    print('-' * 80)
    
    for item in pending_projects:
        p = item['project']
        print(f'{p["id"]:<8} {p["name"]:<20} {p["client"]:<12} {p["deadline"]:<12} {item["days_left"]:<10} {item["progress"]:.1f}%')


def main():
    parser = argparse.ArgumentParser(description='翻译项目管理工具')
    subparsers = parser.add_subparsers(dest='command', help='可用命令')
    
    add_project_parser = subparsers.add_parser('add-project', help='添加新项目')
    add_project_parser.add_argument('name', help='项目名称')
    add_project_parser.add_argument('--client', required=True, help='客户名称')
    add_project_parser.add_argument('--lang-pair', required=True, help='语言对 (如 EN-ZH)')
    add_project_parser.add_argument('--deadline', required=True, help='截止日期 (YYYY-MM-DD)')
    
    add_file_parser = subparsers.add_parser('add-file', help='添加文件到项目')
    add_file_parser.add_argument('project_id', help='项目ID')
    add_file_parser.add_argument('filename', help='文件名')
    add_file_parser.add_argument('--words', type=int, required=True, help='字数')
    add_file_parser.add_argument('--translator', required=True, help='翻译员')
    
    update_file_parser = subparsers.add_parser('update-file', help='更新文件状态')
    update_file_parser.add_argument('file_id', help='文件ID')
    update_file_parser.add_argument('--status', required=True, help=f'状态 ({" / ".join(VALID_STATUSES)})')
    
    progress_parser = subparsers.add_parser('project-progress', help='显示项目进度')
    progress_parser.add_argument('project_id', help='项目ID')
    
    subparsers.add_parser('deadline-check', help='检查即将到期的项目')
    
    args = parser.parse_args()
    
    if args.command is None:
        parser.print_help()
        sys.exit(1)
    
    commands = {
        'add-project': add_project,
        'add-file': add_file,
        'update-file': update_file,
        'project-progress': project_progress,
        'deadline-check': deadline_check
    }
    
    commands[args.command](args)


if __name__ == '__main__':
    main()
