import requests
import json
import os
import ffmpeg
import re
from typing import Optional, Dict, Any, List, Tuple
from datetime import datetime


def load_cookies_from_file(cookie_file: str = "cookie.txt") -> Optional[Dict[str, str]]:
    """
    从文件中加载Cookie
    """
    try:
        if not os.path.exists(cookie_file):
            print(f"Cookie文件 {cookie_file} 不存在，将不使用Cookie")
            return None

        with open(cookie_file, 'r', encoding='utf-8') as f:
            cookie_content = f.read().strip()

        if not cookie_content:
            print("Cookie文件为空，将不使用Cookie")
            return None

        # 解析Cookie字符串为字典
        cookies = {}

        if ';' in cookie_content:
            for item in cookie_content.split(';'):
                item = item.strip()
                if '=' in item:
                    key, value = item.split('=', 1)
                    cookies[key.strip()] = value.strip()
        elif '\n' in cookie_content:
            for line in cookie_content.split('\n'):
                line = line.strip()
                if '=' in line:
                    key, value = line.split('=', 1)
                    cookies[key.strip()] = value.strip()
        elif '=' in cookie_content:
            key, value = cookie_content.split('=', 1)
            cookies[key.strip()] = value.strip()

        if cookies:
            print(f"成功加载Cookie，包含 {len(cookies)} 个字段")
            return cookies
        else:
            print("未能解析Cookie内容，将不使用Cookie")
            return None

    except Exception as e:
        print(f"读取Cookie文件时出错: {e}")
        return None


def get_bilibili_headers(referer: str = "https://www.bilibili.com") -> Dict[str, str]:
    """获取B站请求头"""
    return {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'Referer': referer,
        'Origin': 'https://www.bilibili.com',
        'Accept': 'application/json, text/plain, */*',
        'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
    }


def parse_bangumi_url(url: str) -> Tuple[Optional[str], Optional[str], Optional[str]]:
    """
    解析番剧URL，提取ep_id或season_id

    Args:
        url: 番剧URL

    Returns:
        (ep_id, season_id, bvid) 元组，如果解析失败则返回(None, None, None)
    """
    try:
        # 处理短链接
        if 'b23.tv' in url:
            headers = get_bilibili_headers()
            response = requests.get(url, headers=headers, allow_redirects=False, timeout=10)
            if response.status_code in [301, 302] and 'Location' in response.headers:
                url = response.headers['Location']

        ep_id = None
        season_id = None
        bvid = None

        # 匹配番剧URL的各种格式
        patterns = [
            # ep_id 格式: /bangumi/play/ep123456
            r'/bangumi/play/ep(\d+)',
            # ss_id 格式: /bangumi/play/ss123456
            r'/bangumi/play/ss(\d+)',
            # 带参数的ep_id
            r'ep_id=(\d+)',
            # 带参数的season_id
            r'season_id=(\d+)',
            # 普通视频BV号（某些番剧也可能用BV号）
            r'/(BV\w+)',
            r'bvid=(BV\w+)'
        ]

        for pattern in patterns:
            match = re.search(pattern, url)
            if match:
                if 'ep' in pattern:
                    ep_id = match.group(1)
                    print(f"提取到ep_id: {ep_id}")
                    break
                elif 'ss' in pattern:
                    season_id = match.group(1)
                    print(f"提取到season_id: {season_id}")
                    break
                elif 'BV' in pattern:
                    bvid = match.group(1)
                    if bvid.startswith('BV'):
                        print(f"提取到BV号: {bvid}")
                        break

        if not (ep_id or season_id or bvid):
            print("无法从URL中提取番剧信息")
            return None, None, None

        return ep_id, season_id, bvid

    except Exception as e:
        print(f"解析URL时出错: {e}")
        return None, None, None


def get_bangumi_cid(ep_id: str, cookies: Optional[Dict[str, str]] = None) -> Optional[Dict[str, Any]]:
    """
    通过ep_id获取番剧的详细信息

    Args:
        ep_id: 剧集ID
        cookies: Cookie字典

    Returns:
        包含cid等信息的字典
    """
    try:
        # 番剧信息API
        api_url = "https://api.bilibili.com/pgc/view/web/season"
        params = {
            'ep_id': ep_id
        }

        headers = get_bilibili_headers("https://www.bilibili.com/bangumi/play/ep" + ep_id)

        request_params = {
            'url': api_url,
            'params': params,
            'headers': headers,
            'timeout': 15
        }

        if cookies:
            request_params['cookies'] = cookies

        print("正在获取番剧信息...")
        response = requests.get(**request_params)
        data = response.json()

        if data.get('code') == 0:
            result = data.get('result', {})

            # 获取当前剧集信息
            episodes = result.get('episodes', [])
            current_ep = None

            for ep in episodes:
                if ep.get('ep_id') == int(ep_id):
                    current_ep = ep
                    break

            if not current_ep and episodes:
                # 如果没有找到匹配的ep_id，默认使用第一集
                current_ep = episodes[0]
                print(f"使用默认剧集: 第{current_ep.get('title')}集")

            if current_ep:
                cid = str(current_ep.get('cid'))
                title = result.get('title', '未知番剧')
                ep_title = current_ep.get('long_title', '') or current_ep.get('title', '')

                print(f"番剧标题: {title}")
                print(f"剧集: {ep_title}")
                print(f"获取到CID: {cid}")

                return {
                    'cid': cid,
                    'aid': str(current_ep.get('aid')),
                    'ep_id': ep_id,
                    'title': title,
                    'ep_title': ep_title
                }
            else:
                print("未找到剧集信息")
                return None
        else:
            print(f"API返回错误: {data.get('message')}")
            return None

    except Exception as e:
        print(f"获取番剧信息时出错: {e}")
        return None


def get_bangumi_playinfo(ep_id: str, cid: str, cookies: Optional[Dict[str, str]] = None) -> Optional[Dict[str, Any]]:
    """
    通过番剧API获取视频流信息

    Args:
        ep_id: 剧集ID
        cid: 视频CID
        cookies: Cookie字典

    Returns:
        播放信息字典
    """
    try:
        # 番剧播放信息API (pgc接口)
        api_url = "https://api.bilibili.com/pgc/player/web/playurl"

        params = {
            'ep_id': ep_id,
            'cid': cid,
            'qn': 0,  # 0表示获取所有清晰度
            'fnval': 4048,  # 启用DASH格式
            'fourk': 1,  # 允许4K
            'fnver': 0
        }

        headers = get_bilibili_headers(f"https://www.bilibili.com/bangumi/play/ep{ep_id}")

        request_params = {
            'url': api_url,
            'params': params,
            'headers': headers,
            'timeout': 15
        }

        if cookies:
            request_params['cookies'] = cookies

        print("正在通过番剧API获取视频信息...")
        response = requests.get(**request_params)
        data = response.json()

        if data.get('code') == 0:
            play_info = data.get('result', {})

            if 'dash' in play_info:
                print("成功获取DASH格式视频信息")
                videos = play_info.get('dash', {}).get('video', [])
                if videos:
                    print(f"可用视频流: {len(videos)}个")
                return play_info
            else:
                print("未找到DASH格式")
                return play_info
        else:
            print(f"API返回错误: {data.get('message')}")
            return None

    except Exception as e:
        print(f"获取播放信息时出错: {e}")
        return None


def get_season_episodes(season_id: str, cookies: Optional[Dict[str, str]] = None) -> Optional[List[Dict[str, Any]]]:
    """
    获取番剧的所有剧集列表

    Args:
        season_id: 季度ID
        cookies: Cookie字典

    Returns:
        剧集列表
    """
    try:
        api_url = "https://api.bilibili.com/pgc/view/web/season"
        params = {
            'season_id': season_id
        }

        headers = get_bilibili_headers("https://www.bilibili.com/bangumi/play/ss" + season_id)

        request_params = {
            'url': api_url,
            'params': params,
            'headers': headers,
            'timeout': 15
        }

        if cookies:
            request_params['cookies'] = cookies

        response = requests.get(**request_params)
        data = response.json()

        if data.get('code') == 0:
            result = data.get('result', {})
            episodes = result.get('episodes', [])

            episode_list = []
            for ep in episodes:
                episode_list.append({
                    'ep_id': str(ep.get('ep_id')),
                    'title': ep.get('title', ''),
                    'long_title': ep.get('long_title', ''),
                    'cid': str(ep.get('cid')),
                    'aid': str(ep.get('aid')),
                    'index': ep.get('index', '')
                })

            print(f"找到 {len(episode_list)} 集")
            return episode_list
        else:
            print(f"API返回错误: {data.get('message')}")
            return None

    except Exception as e:
        print(f"获取剧集列表时出错: {e}")
        return None


def get_available_qualities(play_info: Dict[str, Any]) -> Dict[int, Dict[str, Any]]:
    """
    从播放信息中提取可用的清晰度
    """
    qualities = {}

    quality_desc = {
        127: "8K 超高清",
        126: "4K 超高清",
        125: "HDR 真彩",
        120: "4K 超高清",
        116: "1080P 60帧",
        112: "1080P+ 高码率",
        80: "1080P 高清",
        74: "720P 60帧",
        64: "720P 高清",
        32: "480P 清晰",
        16: "360P 流畅"
    }

    dash = play_info.get('dash', {})
    videos = dash.get('video', [])

    for v in videos:
        q_id = v.get('id')
        if q_id:
            codecs = v.get('codecs', 'unknown')
            width = v.get('width', 0)
            height = v.get('height', 0)
            frame_rate = v.get('frameRate', '')

            qualities[q_id] = {
                'desc': quality_desc.get(q_id, f"未知清晰度 ({q_id})"),
                'codecs': codecs,
                'width': width,
                'height': height,
                'frame_rate': frame_rate
            }

    return qualities


def download_bangumi(ep_info: Dict[str, Any], quality_code: int, cookies: Optional[Dict[str, str]] = None):
    """
    下载番剧剧集

    Args:
        ep_info: 剧集信息 (包含ep_id, cid, title等)
        quality_code: 清晰度代码
        cookies: Cookie字典
    """
    ep_id = ep_info.get('ep_id')
    cid = ep_info.get('cid')
    title = ep_info.get('title', '未知番剧')
    ep_title = ep_info.get('ep_title', '')

    if not ep_id or not cid:
        print("缺少必要的剧集信息")
        return

    # 获取播放信息
    play_info = get_bangumi_playinfo(ep_id, cid, cookies)
    if not play_info:
        print("获取播放信息失败")
        return

    dash = play_info.get('dash', {})
    videos = dash.get('video', [])
    audios = dash.get('audio', [])

    if not videos or not audios:
        print("未找到视频或音频流")
        return

    # 清晰度描述
    quality_desc = {
        127: "8K", 126: "4K", 125: "HDR", 120: "4K",
        116: "1080P60", 112: "1080P+", 80: "1080P",
        74: "720P60", 64: "720P", 32: "480P", 16: "360P"
    }

    # 找到对应清晰度的视频
    selected_video = None
    for v in videos:
        if v.get('id') == quality_code:
            selected_video = v
            break

    if not selected_video:
        print(f"未找到清晰度 {quality_desc.get(quality_code, str(quality_code))} 的视频")
        return

    # 使用第一个音频流
    selected_audio = audios[0]

    # 获取下载链接
    video_url = selected_video.get('baseUrl') or selected_video.get('base_url')
    if not video_url and 'backupUrl' in selected_video:
        video_url = selected_video['backupUrl'][0] if selected_video['backupUrl'] else None

    audio_url = selected_audio.get('baseUrl') or selected_audio.get('base_url')
    if not audio_url and 'backupUrl' in selected_audio:
        audio_url = selected_audio['backupUrl'][0] if selected_audio['backupUrl'] else None

    if not video_url or not audio_url:
        print("获取下载链接失败")
        return

    # 生成文件名
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    video_file = f"video_{timestamp}.m4s"
    audio_file = f"audio_{timestamp}.m4s"

    # 清理文件名中的非法字符
    safe_title = re.sub(r'[\\/*?:"<>|]', "", title)
    safe_ep_title = re.sub(r'[\\/*?:"<>|]', "", ep_title)

    quality_name = quality_desc.get(quality_code, str(quality_code))
    output_file = f"{safe_title}_{safe_ep_title}_{quality_name}.mp4"

    try:
        # 准备下载请求参数
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
            'Referer': f'https://www.bilibili.com/bangumi/play/ep{ep_id}'
        }

        request_params = {
            'headers': headers,
            'stream': True,
            'timeout': 30
        }

        if cookies:
            request_params['cookies'] = cookies

        # 下载视频
        print(f"\n开始下载: {safe_title} - {safe_ep_title}")
        print(f"清晰度: {quality_name}")
        print(f"视频编码: {selected_video.get('codecs', '未知')}")
        print(f"分辨率: {selected_video.get('width', 0)}x{selected_video.get('height', 0)}")

        print("下载视频中...")
        v_response = requests.get(video_url, **request_params)
        v_response.raise_for_status()
        total_size = int(v_response.headers.get('content-length', 0))
        downloaded = 0

        if total_size > 0:
            size_mb = total_size / (1024 * 1024)
            print(f"视频大小: {size_mb:.2f} MB")

        with open(video_file, 'wb') as f:
            for chunk in v_response.iter_content(chunk_size=8192):
                if chunk:
                    f.write(chunk)
                    downloaded += len(chunk)
                    if total_size > 0:
                        progress = (downloaded / total_size) * 100
                        print(f"\r视频下载进度: {progress:.1f}%", end='', flush=True)
        print("\r视频下载完成！          ")

        # 下载音频
        print("\n下载音频中...")
        a_response = requests.get(audio_url, **request_params)
        a_response.raise_for_status()
        total_size = int(a_response.headers.get('content-length', 0))
        downloaded = 0

        if total_size > 0:
            size_mb = total_size / (1024 * 1024)
            print(f"音频大小: {size_mb:.2f} MB")

        with open(audio_file, 'wb') as f:
            for chunk in a_response.iter_content(chunk_size=8192):
                if chunk:
                    f.write(chunk)
                    downloaded += len(chunk)
                    if total_size > 0:
                        progress = (downloaded / total_size) * 100
                        print(f"\r音频下载进度: {progress:.1f}%", end='', flush=True)
        print("\r音频下载完成！          ")

        # 合并音视频
        print("\n合并音视频中...")

        video_input = ffmpeg.input(video_file)
        audio_input = ffmpeg.input(audio_file)

        (
            ffmpeg
            .output(video_input, audio_input, output_file,
                    vcodec='copy',
                    acodec='aac',
                    strict='experimental')
            .run(overwrite_output=True, capture_stdout=True, capture_stderr=True)
        )

        print(f"合并完成: {output_file}")

        # 删除临时文件
        os.remove(video_file)
        os.remove(audio_file)
        print("临时文件已清理")

    except ffmpeg.Error as e:
        print(f"合并失败: {e.stderr.decode()}")
        for f in [video_file, audio_file, output_file]:
            if os.path.exists(f):
                try:
                    os.remove(f)
                except:
                    pass
    except Exception as e:
        print(f"下载或合并过程中出错: {e}")
        for f in [video_file, audio_file, output_file]:
            if os.path.exists(f):
                try:
                    os.remove(f)
                except:
                    pass


def main():
    """主函数"""
    print("=" * 50)
    print("B站番剧下载工具")
    print("=" * 50)

    # 加载Cookie
    print("\n正在加载Cookie...")
    cookies = load_cookies_from_file("cookie.txt")
    if cookies:
        print("Cookie加载成功")
    else:
        print("未使用Cookie，可能无法下载高清晰度视频")

    # 让用户输入URL
    print("\n请输入番剧URL (支持格式: https://www.bilibili.com/bangumi/play/ep123456 或 ss123456)")
    url = input("URL: ").strip()

    if not url:
        print("URL不能为空")
        return

    # 解析URL
    print("\n正在解析URL...")
    ep_id, season_id, bvid = parse_bangumi_url(url)

    if season_id:
        # 如果是season_id，显示所有剧集让用户选择
        print(f"\n获取番剧 {season_id} 的剧集列表...")
        episodes = get_season_episodes(season_id, cookies)

        if not episodes:
            print("获取剧集列表失败")
            return

        print("\n剧集列表:")
        print("-" * 60)
        for i, ep in enumerate(episodes, 1):
            ep_title = ep.get('long_title') or ep.get('title', '')
            print(f"{i:2d}. 第{ep.get('index')}集 - {ep_title} (ep_id: {ep.get('ep_id')})")
        print("-" * 60)

        while True:
            try:
                choice = int(input("\n请选择要下载的剧集 (输入序号): "))
                if 1 <= choice <= len(episodes):
                    selected_ep = episodes[choice - 1]
                    ep_id = selected_ep.get('ep_id')
                    break
                else:
                    print(f"请输入1-{len(episodes)}之间的数字")
            except ValueError:
                print("请输入数字")

    if ep_id:
        # 获取剧集信息
        print(f"\n获取剧集信息 (ep_id: {ep_id})...")
        ep_info = get_bangumi_cid(ep_id, cookies)

        if not ep_info:
            print("获取剧集信息失败")
            return

        # 获取播放信息获取可用清晰度
        play_info = get_bangumi_playinfo(ep_id, ep_info['cid'], cookies)

        if not play_info:
            print("获取视频信息失败")
            return

        # 获取可用清晰度
        qualities = get_available_qualities(play_info)

        if not qualities:
            print("未找到可用清晰度")
            return

        # 显示可用清晰度
        print("\n可用清晰度:")
        print("-" * 60)

        sorted_qualities = sorted(qualities.items(), reverse=True)
        for q_id, q_info in sorted_qualities:
            frame_info = f" {q_info['frame_rate']}" if q_info['frame_rate'] else ""
            codec_info = f" [{q_info['codecs'].split('.')[0]}]" if q_info['codecs'] != 'unknown' else ""
            print(f"  {q_id}: {q_info['desc']}{frame_info}{codec_info} ({q_info['width']}x{q_info['height']})")

        print("-" * 60)

        # 让用户选择清晰度
        while True:
            try:
                choice = int(input("\n请输入清晰度代码: "))
                if choice in qualities:
                    break
                else:
                    print("请输入列表中的清晰度代码")
            except ValueError:
                print("请输入数字")

        # 下载
        download_bangumi(ep_info, choice, cookies)

    else:
        print("无法解析番剧信息")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n程序被用户中断")
    except Exception as e:
        print(f"\n程序运行出错: {e}")