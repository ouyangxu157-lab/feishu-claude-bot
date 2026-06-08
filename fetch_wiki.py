"""
飞书 Wiki 文档抓取脚本 v2
按块树结构递归处理，正确处理嵌套内容（引用、表格等）
"""
import os
import sys
import json
import httpx
from dotenv import dotenv_values

env_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), '.env')
config = dotenv_values(env_path)

APP_ID = config.get('FEISHU_APP_ID', '')
APP_SECRET = config.get('FEISHU_APP_SECRET', '')
BASE_URL = 'https://open.feishu.cn/open-apis'


def get_tenant_token():
    resp = httpx.post(f'{BASE_URL}/auth/v3/tenant_access_token/internal', json={
        'app_id': APP_ID, 'app_secret': APP_SECRET
    })
    data = resp.json()
    if data.get('code') != 0:
        print(f"获取 token 失败: {data}")
        sys.exit(1)
    return data['tenant_access_token']


def get_wiki_node(token, node_token):
    resp = httpx.get(f'{BASE_URL}/wiki/v2/spaces/get_node', params={'token': node_token}, headers={
        'Authorization': f'Bearer {token}'
    })
    data = resp.json()
    if data.get('code') != 0:
        return None
    return data.get('data', {}).get('node')


def get_doc_content(token, document_id):
    resp = httpx.get(f'{BASE_URL}/docx/v1/documents/{document_id}/raw_content', headers={
        'Authorization': f'Bearer {token}'
    })
    data = resp.json()
    if data.get('code') != 0:
        return None
    return data.get('data', {}).get('content')


def get_all_doc_blocks(token, document_id):
    all_blocks = []
    page_token = None
    while True:
        params = {'page_size': 500}
        if page_token:
            params['page_token'] = page_token
        resp = httpx.get(f'{BASE_URL}/docx/v1/documents/{document_id}/blocks',
                         params=params, headers={'Authorization': f'Bearer {token}'})
        data = resp.json()
        if data.get('code') != 0:
            break
        all_blocks.extend(data.get('data', {}).get('items', []))
        page_token = data.get('data', {}).get('page_token')
        if not page_token:
            break
    return all_blocks


def get_wiki_sub_nodes(token, space_id, parent_node_token, page_size=50, page_token=None):
    url = f'{BASE_URL}/wiki/v2/spaces/{space_id}/nodes'
    params = {'parent_node_token': parent_node_token, 'page_size': page_size}
    if page_token:
        params['page_token'] = page_token
    resp = httpx.get(url, params=params, headers={'Authorization': f'Bearer {token}'})
    data = resp.json()
    if data.get('code') != 0:
        return [], None
    return data.get('data', {}).get('items', []), data.get('data', {}).get('page_token')


# 块类型常量
PAGE = 1
TEXT = 2
HEADING1 = 3
HEADING2 = 4
HEADING3 = 5
HEADING4 = 6
HEADING5 = 7
HEADING6 = 8
CODE = 11
BULLET = 12
ORDERED = 13
TODO = 15
DIVIDER = 22
TABLE = 31
TABLE_CELL = 32
QUOTE_CONTAINER = 34
ORDERED_LIST_CONTAINER = 35
BULLET_LIST_CONTAINER = 36
IMAGE = 27
FILE = 28
CALLOUT = 24

HEADING_KEYS = {
    HEADING1: 'heading1', HEADING2: 'heading2', HEADING3: 'heading3',
    HEADING4: 'heading4', HEADING5: 'heading5', HEADING6: 'heading6',
}


def extract_text(rich_text_list):
    if not rich_text_list:
        return ''
    parts = []
    for elem in rich_text_list:
        text_run = elem.get('text_run', {})
        content = text_run.get('content', '')
        style = text_run.get('text_element_style', {})
        if style.get('bold'):
            content = f'**{content}**'
        if style.get('italic'):
            content = f'*{content}*'
        if style.get('strikethrough'):
            content = f'~~{content}~~'
        if style.get('inline_code'):
            content = f'`{content}`'
        link = style.get('link', {})
        if link:
            content = f'[{content}]({link.get("url", "")})'
        parts.append(content)
    return ''.join(parts)


def blocks_to_tree(all_blocks):
    """构建 block_id -> block 的索引，返回根块"""
    block_map = {}
    for b in all_blocks:
        block_map[b['block_id']] = b

    # 找到 page 类型的根块
    root = None
    for b in all_blocks:
        if b['block_type'] == PAGE:
            root = b
            break

    return root, block_map


def render_block(block, block_map, depth=0, list_counter=None):
    """递归渲染一个块为 Markdown"""
    block_type = block.get('block_type')
    children_ids = block.get('children', [])

    # 容器类：递归渲染子块
    if block_type == PAGE:
        lines = []
        for cid in children_ids:
            child = block_map.get(cid)
            if child:
                rendered = render_block(child, block_map, depth)
                if rendered:
                    lines.append(rendered)
        return '\n\n'.join(lines)

    elif block_type == QUOTE_CONTAINER:
        lines = []
        for cid in children_ids:
            child = block_map.get(cid)
            if child:
                rendered = render_block(child, block_map, depth)
                if rendered:
                    # 每行加 > 前缀
                    for line in rendered.split('\n'):
                        lines.append(f'> {line}')
        return '\n'.join(lines)

    elif block_type in (BULLET_LIST_CONTAINER, ORDERED_LIST_CONTAINER):
        lines = []
        counter = 1
        for cid in children_ids:
            child = block_map.get(cid)
            if child:
                rendered = render_block(child, block_map, depth, list_counter=counter if block_type == ORDERED_LIST_CONTAINER else None)
                if rendered:
                    lines.append(rendered)
                if block_type == ORDERED_LIST_CONTAINER:
                    counter += 1
        return '\n'.join(lines)

    elif block_type == TABLE:
        return render_table(block, block_map)

    elif block_type == TABLE_CELL:
        # 表格单元格内容
        lines = []
        for cid in children_ids:
            child = block_map.get(cid)
            if child:
                rendered = render_block(child, block_map, depth)
                if rendered:
                    lines.append(rendered)
        return '<br>'.join(lines)

    # 内容类：直接渲染
    elif block_type in HEADING_KEYS:
        key = HEADING_KEYS[block_type]
        level = block_type - 2
        text = extract_text(block.get(key, {}).get('elements', []))
        return f'{"#" * level} {text}'

    elif block_type == TEXT:
        text = extract_text(block.get('text', {}).get('elements', []))
        return text

    elif block_type == BULLET:
        text = extract_text(block.get('bullet', {}).get('elements', []))
        # 处理子块（缩进的列表项）
        sub_lines = [f'- {text}']
        for cid in children_ids:
            child = block_map.get(cid)
            if child:
                rendered = render_block(child, block_map, depth + 1)
                if rendered:
                    for line in rendered.split('\n'):
                        sub_lines.append(f'  {line}')
        return '\n'.join(sub_lines)

    elif block_type == ORDERED:
        text = extract_text(block.get('ordered', {}).get('elements', []))
        num = list_counter or 1
        sub_lines = [f'{num}. {text}']
        for cid in children_ids:
            child = block_map.get(cid)
            if child:
                rendered = render_block(child, block_map, depth + 1)
                if rendered:
                    for line in rendered.split('\n'):
                        sub_lines.append(f'   {line}')
        return '\n'.join(sub_lines)

    elif block_type == TODO:
        todo = block.get('todo', {})
        text = extract_text(todo.get('elements', []))
        checked = 'x' if todo.get('style', {}).get('checked') else ' '
        return f'- [{checked}] {text}'

    elif block_type == CODE:
        code = block.get('code', {})
        text = extract_text(code.get('elements', []))
        lang = code.get('style', {}).get('language', '')
        return f'```{lang}\n{text}\n```'

    elif block_type == DIVIDER:
        return '---'

    elif block_type == IMAGE:
        return '[图片]'

    elif block_type == FILE:
        return '[文件]'

    elif block_type == CALLOUT:
        text = extract_text(block.get('callout', {}).get('elements', []))
        return f'> 💡 {text}'

    return ''


def render_table(table_block, block_map):
    """渲染表格为 Markdown"""
    cells = table_block.get('table', {}).get('cells', [])
    if not cells:
        return ''

    # 获取表格属性（行列数）
    table_prop = table_block.get('table', {}).get('property', {})
    num_cols = table_prop.get('column_size', 0)
    num_rows = table_prop.get('row_size', 0)
    has_header = table_prop.get('header_row', False)

    if num_rows == 0 or num_cols == 0:
        return '[空表格]'

    # 渲染每个单元格
    cell_contents = []
    for cell_id in cells:
        cell_block = block_map.get(cell_id)
        if cell_block:
            content = render_block(cell_block, block_map)
            cell_contents.append(content.replace('\n', ' '))
        else:
            cell_contents.append('')

    # 构建表格行
    rows = []
    for r in range(num_rows):
        row = []
        for c in range(num_cols):
            idx = r * num_cols + c
            row.append(cell_contents[idx] if idx < len(cell_contents) else '')
        rows.append(row)

    if not rows:
        return '[空表格]'

    # 转为 Markdown 表格
    lines = []
    # 表头
    if has_header and rows:
        header = '| ' + ' | '.join(rows[0]) + ' |'
        separator = '| ' + ' | '.join(['---'] * len(rows[0])) + ' |'
        lines.append(header)
        lines.append(separator)
        data_rows = rows[1:]
    else:
        # 没有表头，用第一行当表头
        header = '| ' + ' | '.join(rows[0]) + ' |' if rows else ''
        separator = '| ' + ' | '.join(['---'] * len(rows[0])) + ' |' if rows else ''
        lines.append(header)
        lines.append(separator)
        data_rows = rows[1:]
    for row in data_rows:
        line = '| ' + ' | '.join(row) + ' |'
        lines.append(line)

    return '\n'.join(lines)


def fetch_document_full(token, document_id):
    all_blocks = get_all_doc_blocks(token, document_id)
    root, block_map = blocks_to_tree(all_blocks)

    if root:
        md_content = render_block(root, block_map)
    else:
        md_content = ''

    raw_content = get_doc_content(token, document_id)
    return md_content, raw_content


def fetch_all_wiki_content(token, space_id, parent_node_token, depth=0, visited=None):
    if visited is None:
        visited = set()
    if parent_node_token in visited:
        return []
    visited.add(parent_node_token)

    results = []
    indent = '  ' * depth

    node_info = get_wiki_node(token, parent_node_token)
    if not node_info:
        print(f"{indent}跳过节点 {parent_node_token}（无法获取信息）")
        return results

    obj_token = node_info.get('obj_token', '')
    obj_type = node_info.get('obj_type', '')
    title = node_info.get('title', '未命名')

    print(f"{indent}正在抓取: {title} (类型: {obj_type})")

    md_content = ''
    raw_content = ''
    if obj_type in ('docx', 'doc'):
        md_content, raw_content = fetch_document_full(token, obj_token)
    elif obj_type == 'sheet':
        raw_content = '[飞书表格 - 需要单独导出]'
        md_content = raw_content
    elif obj_type == 'bitable':
        raw_content = '[飞书多维表格 - 需要单独导出]'
        md_content = raw_content
    else:
        print(f"{indent}  不支持的文档类型: {obj_type}")

    results.append({
        'node_token': parent_node_token,
        'obj_token': obj_token,
        'obj_type': obj_type,
        'title': title,
        'depth': depth,
        'md_content': md_content,
        'raw_content': raw_content,
    })

    all_sub_nodes = []
    page_token = None
    while True:
        sub_nodes, page_token = get_wiki_sub_nodes(token, space_id, parent_node_token, page_token=page_token)
        all_sub_nodes.extend(sub_nodes)
        if not page_token:
            break

    for sub_node in all_sub_nodes:
        sub_node_token = sub_node.get('node_token', '')
        if sub_node_token:
            results.extend(fetch_all_wiki_content(token, space_id, sub_node_token, depth + 1, visited))

    return results


def sanitize_filename(name):
    for c in '<>:"/\\|?*':
        name = name.replace(c, '_')
    return name.strip()[:100]


def main():
    node_token = 'UuHhwqFsziRs9XkNR2ccWglrnpn'
    output_dir = os.path.expanduser('~/Desktop/飞书文档备份')

    print("=== 飞书 Wiki 文档抓取 v2 ===\n")

    token = get_tenant_token()
    print("令牌获取成功\n")

    root_node = get_wiki_node(token, node_token)
    if not root_node:
        print("无法获取文档信息")
        sys.exit(1)

    space_id = root_node.get('space_id', '')
    root_title = root_node.get('title', '未命名')
    print(f"文档标题: {root_title}")
    print(f"空间 ID: {space_id}\n")

    all_pages = fetch_all_wiki_content(token, space_id, node_token)
    print(f"\n共抓取 {len(all_pages)} 个页面\n")

    os.makedirs(output_dir, exist_ok=True)

    for page in all_pages:
        prefix = '  ' * page['depth']
        filename = sanitize_filename(page['title'])
        if page['depth'] > 0:
            filename = f"{'_' * page['depth']}{filename}"

        md_path = os.path.join(output_dir, f'{filename}.md')
        with open(md_path, 'w', encoding='utf-8') as f:
            f.write(f'# {page["title"]}\n\n')
            if page['md_content']:
                f.write(page['md_content'])
            else:
                f.write(page['raw_content'] or '[无法获取内容]')
        print(f"{prefix}已保存: {filename}.md")

    index_path = os.path.join(output_dir, '00_目录.md')
    with open(index_path, 'w', encoding='utf-8') as f:
        f.write(f'# {root_title} - 文档目录\n\n')
        f.write(f'抓取时间: {__import__("datetime").datetime.now().strftime("%Y-%m-%d %H:%M")}\n')
        f.write(f'总共 {len(all_pages)} 个页面\n\n')
        for page in all_pages:
            indent = '  ' * page['depth']
            filename = sanitize_filename(page['title'])
            if page['depth'] > 0:
                filename = f"{'_' * page['depth']}{filename}"
            f.write(f'{indent}- [{page["title"]}]({filename}.md) ({page["obj_type"]})\n')

    print(f"\n=== 完成 ===")
    print(f"所有文件已保存到: {output_dir}")


if __name__ == '__main__':
    main()
