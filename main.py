from googleapiclient.discovery import build
from googletrans import Translator
ts = Translator()
from datetime import datetime
import json
import os
from jinja2 import Template
from zoneinfo import ZoneInfo
import time
import random
import warnings
from concurrent.futures import ThreadPoolExecutor
import threading

warnings.filterwarnings('ignore')

print_lock = threading.Lock()
result_lock = threading.Lock()

def translate_text(text, max_retries=3):
    """使用googletrans翻译文本"""
    for attempt in range(max_retries):
        try:
            time.sleep(random.uniform(0.5, 1))
            result = ts.translate(text, dest='zh-cn', src='auto')
            return result.text
        except Exception as e:
            continue
    return text

def get_video_duration(duration):
    """转换视频时长格式"""
    duration = duration.replace('PT', '')
    hours = 0
    minutes = 0
    seconds = 0

    if 'H' in duration:
        hours = int(duration.split('H')[0])
        duration = duration.split('H')[1]
    if 'M' in duration:
        minutes = int(duration.split('M')[0])
        duration = duration.split('M')[1]
    if 'S' in duration:
        seconds = int(duration.split('S')[0])

    if hours > 0:
        return f"{hours}:{minutes:02d}:{seconds:02d}"
    else:
        return f"{minutes}:{seconds:02d}"

def process_video(video, region):
    """处理单个视频信息"""
    try:
        # 使用 .get() 避免字段缺失导致 Key Error
        snippet = video.get('snippet', {})
        video_id = video.get('id', '')
        video_title = snippet.get('title', '无标题')
        
        # 翻译处理：增加 try-except 确保翻译失败不中断程序
        try:
            translated_title = translate_text(video_title)
        except Exception as e:
            print(f"翻译失败 ({video_title}): {str(e)}")
            translated_title = video_title
        
        # 处理上传时间（带默认值保护）
        published_at_str = snippet.get('publishedAt')
        shanghai_tz = ZoneInfo("Asia/Shanghai")
        if published_at_str:
            published_at = datetime.fromisoformat(published_at_str.replace('Z', '+00:00'))
            published_at = published_at.astimezone(shanghai_tz)
        else:
            published_at = datetime.now(shanghai_tz)
        
        # 计算发布时间差
        now = datetime.now(shanghai_tz)
        time_diff = now - published_at
        
        if time_diff.days > 365:
            upload_time = f"{time_diff.days // 365}年前"
        elif time_diff.days > 30:
            upload_time = f"{time_diff.days // 30}个月前"
        elif time_diff.days > 0:
            upload_time = f"{time_diff.days}天前"
        elif time_diff.seconds // 3600 > 0:
            upload_time = f"{time_diff.seconds // 3600}小时前"
        else:
            upload_time = f"{time_diff.seconds // 60}分钟前"
        
        # 关键修复：安全获取播放量 viewCount
        stats = video.get('statistics', {})
        # 如果 viewCount 不存在，默认设为 0
        view_count_str = stats.get('viewCount', '0')
        view_count = int(view_count_str)
        
        # 获取视频时长（带默认值保护）
        duration_str = video.get('contentDetails', {}).get('duration', 'PT0S')
        video_duration = get_video_duration(duration_str)
        
        # 封面图逻辑保持不变
        thumbnail_urls = [
            f"https://i.ytimg.com/vi/{video_id}/maxresdefault.jpg",
            f"https://i.ytimg.com/vi/{video_id}/sddefault.jpg",
            f"https://i.ytimg.com/vi/{video_id}/hqdefault.jpg",
            f"https://i.ytimg.com/vi/{video_id}/mqdefault.jpg",
            f"https://i.ytimg.com/vi/{video_id}/default.jpg"
        ]
        
        return {
            '原标题': video_title,
            '中文标题': translated_title,
            '创作者': snippet.get('channelTitle', '未知频道'),
            'URL': f"https://www.youtube.com/watch?v={video_id}",
            '时长': video_duration,
            '播放量': view_count,
            '地区': region,
            '上传时间': upload_time,
            'thumbnail': thumbnail_urls
        }
    except Exception as e:
        # 这里记录具体的错误原因，方便调试
        print(f"处理视频 {video.get('id', 'unknown')} 时出错: {str(e)}")
        return None

def get_trending_videos(api_key, region_code, region_name):
    """获取指定地区的视频"""
    youtube = build('youtube', 'v3', developerKey=api_key)
    
    try:
        request = youtube.videos().list(
            part='snippet,contentDetails,statistics',
            chart='mostPopular',
            regionCode=region_code,
            maxResults=25  # 每个地区获取50个视频
        )
        
        response = request.execute()
        videos = response['items']
        
        # 使用线程池处理视频
        with ThreadPoolExecutor(max_workers=10) as executor:
            futures = [
                executor.submit(process_video, video, region_name)
                for video in videos
            ]
            
            results = []
            for future in futures:
                result = future.result()
                if result:
                    results.append(result)
        
        return sorted(results, key=lambda x: x['播放量'], reverse=True)
        
    except Exception as e:
        # 不再静默返回空列表，否则工作流会只提交 index.html 而留下过期的视频页
        raise RuntimeError(f"获取{region_name}视频数据时出错: {str(e)}") from e

def generate_html(videos, template_path, output_path):
    """生成HTML报告，返回写入页面的生成时间"""
    if not videos:
        raise RuntimeError("没有可生成的视频数据")

    with open(template_path, 'r', encoding='utf-8') as f:
        template_content = f.read()

    template = Template(template_content)
    current_time = datetime.now(ZoneInfo("Asia/Shanghai")).strftime('%Y年%m月%d日 %H:%M')

    html_content = template.render(
        videos=videos,
        current_time=current_time,
        regions=videos[0]['地区'] if videos else '',
        update_time=current_time
    )

    with open(output_path, 'w', encoding='utf-8') as f:
        f.write(html_content)

    return current_time

def update_index_html(update_times):
    """按实际生成时间更新 index.html 中各链接的时间标签"""
    import re
    try:
        with open('index.html', 'r', encoding='utf-8') as f:
            content = f.read()

        for file_name, current_time in update_times.items():
            pattern = r"(<a\s+href=['\"]?" + re.escape(file_name) + r"['\"][^>]*title=\")更新时间: [^\"]*(\")"
            content, count = re.subn(pattern, lambda m: m.group(1) + "更新时间: " + current_time + m.group(2), content)
            print(f"已更新 index.html 中 {file_name} 的时间标签（{count} 处）")

        with open('index.html', 'w', encoding='utf-8') as f:
            f.write(content)
    except Exception as e:
        print(f"更新index.html时出错: {str(e)}")

def main():
    api_key = os.environ.get('YOUTUBE_API_KEY')
    if not api_key:
        raise ValueError("未设置YOUTUBE_API_KEY环境变量")
    
    regions = [
        {'code': 'US', 'name': '美国', 'file': 'us.html'},
        {'code': 'HK', 'name': '中国香港', 'file': 'hk.html'},
        {'code': 'TW', 'name': '中国台湾', 'file': 'tw.html'}
    ]
    
    update_times = {}
    failed = []

    for region in regions:
        print(f"正在获取{region['name']}地区的热门视频...")
        try:
            videos = get_trending_videos(api_key, region['code'], region['name'])
            if not videos:
                raise RuntimeError(f"未能获取到{region['name']}地区的视频")

            print(f"成功获取到 {len(videos)} 个{region['name']}视频")
            current_time = generate_html(videos, 'template.html', region['file'])
            update_times[region['file']] = current_time
            print(f"已生成 {region['file']}（数据更新时间：{current_time}）")
        except Exception as e:
            failed.append(region['name'])
            print(f"更新 {region['file']} 失败: {str(e)}")

    # 只记录实际成功生成的时间，避免页面没更新却把首页提示改成最新时间
    if update_times:
        update_index_html(update_times)

    if failed:
        raise SystemExit(f"以下地区更新失败，请检查 API Key / 配额：{', '.join(failed)}")

if __name__ == '__main__':
    main()
