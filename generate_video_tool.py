import requests
import feedparser
from bs4 import BeautifulSoup
import json
import time
import cv2
import numpy as np
from datetime import datetime
import os
import textwrap
import random
from urllib.parse import urlparse
import logging
from gtts import gTTS
from moviepy.editor import VideoFileClip, concatenate_videoclips, AudioFileClip, concatenate_audioclips, CompositeAudioClip
from PIL import Image
import io

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class AINewsVideoGenerator:
    def __init__(self, config_file='config.json'):
        """Initialize the enhanced video generator"""
        self.config = self.load_config(config_file)
        self.trends = []
        self.script = []
        self.audio_files = []
        self.audio_durations = []  
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        }
        
        # Create output directory
        os.makedirs(self.config['output']['directory'], exist_ok=True)
        
        logger.info("Enhanced AI News Video Generator initialized")

    def load_config(self, config_file):
        """Load configuration from JSON file"""
        try:
            with open(config_file, 'r') as f:
                config = json.load(f)
        except:
            config = {}
        
        # Set default values if they don't exist in the config
        defaults = {
            "sources": {
                "google_news": {
                    "enabled": True,
                    "rss_urls": [
                        "https://news.google.com/rss?hl=en-US&gl=US&ceid=US:en",
                        "https://news.google.com/rss/topics/CAAqJggKIiBDQkFTRWdvSUwyMHZNRGx6TVdZU0FtVnVHZ0pWVXlnQVAB?hl=en-US&gl=US&ceid=US:en"
                    ]
                },
                "reddit": {
                    "enabled": True,
                    "subreddits": ["news", "worldnews", "technology"]
                },
                "hacker_news": {
                    "enabled": True
                },
                "additional_rss": {
                    "enabled": False,
                    "feeds": []
                }
            },
            "video": {
                "width": 1920,
                "height": 1080,
                "fps": 30,
                "background_color": [25, 25, 25],
                "text_color": [255, 255, 255],
                "highlight_color": [0, 150, 255],
                "font_scale": 1.2,
                "line_spacing": 40,
                "margin": 60,
                "segment_duration": 8,
                "intro_duration": 5,
                "outro_duration": 5
            },
            "output": {
                "directory": "output_videos",
                "max_trends": 5,
                "cleanup": True
            },
            "debug": {
                "log_level": "INFO",
                "save_intermediate": False
            },
            "apis": {
                "pexels": ""
            }
        }
        
        # Merge defaults with loaded config
        for key in defaults:
            if key not in config:
                config[key] = defaults[key]
            elif isinstance(defaults[key], dict):
                for subkey in defaults[key]:
                    if subkey not in config[key]:
                        config[key][subkey] = defaults[key][subkey]
        
        return config

    def scrape_google_news(self):
        """Scrape news from Google News RSS feeds"""
        if not self.config['sources']['google_news']['enabled']:
            return []
        
        trends = []
        for url in self.config['sources']['google_news']['rss_urls']:
            try:
                feed = feedparser.parse(url)
                for entry in feed.entries[:3]:  # Get top 3 from each category
                    # Clean the description/summary
                    description = entry.get('description', '')
                    if description:
                        # Parse HTML and extract clean text
                        soup = BeautifulSoup(description, 'html.parser')
                        clean_summary = soup.get_text(strip=True)
                        # Remove extra whitespace and limit length
                        clean_summary = ' '.join(clean_summary.split())[:300] + '...' if len(clean_summary) > 300 else clean_summary
                    else:
                        clean_summary = "Breaking news story from Google News."
                    
                    trends.append({
                        'title': entry.title.strip(),
                        'summary': clean_summary,
                        'source': 'Google News',
                        'url': entry.link
                    })
            except Exception as e:
                logger.warning(f"Failed to scrape Google News ({url}): {e}")
        return trends

    def scrape_reddit(self):
        """Scrape news from Reddit"""
        if not self.config['sources']['reddit']['enabled']:
            return []
        
        trends = []
        for subreddit in self.config['sources']['reddit']['subreddits']:
            try:
                url = f"https://www.reddit.com/r/{subreddit}/top.json?t=day&limit=3"
                response = requests.get(url, headers=self.headers)
                response.raise_for_status()
                
                for post in response.json()['data']['children'][:3]:
                    # Clean the selftext content
                    selftext = post['data']['selftext']
                    if selftext:
                        # Remove markdown formatting and limit length
                        clean_text = selftext.replace('*', '').replace('#', '').replace('>', '')
                        clean_summary = clean_text[:200] + '...' if len(clean_text) > 200 else clean_text
                    else:
                        clean_summary = f"Popular post with {post['data']['score']} upvotes on r/{subreddit}"
                    
                    trends.append({
                        'title': post['data']['title'].strip(),
                        'summary': clean_summary,
                        'source': f"Reddit r/{subreddit}",
                        'url': f"https://reddit.com{post['data']['permalink']}"
                    })
            except Exception as e:
                logger.warning(f"Failed to scrape Reddit r/{subreddit}: {e}")
        return trends

    def scrape_hacker_news(self):
        """Scrape top stories from Hacker News"""
        if not self.config['sources']['hacker_news']['enabled']:
            return []
        
        try:
            url = "https://hacker-news.firebaseio.com/v0/topstories.json"
            response = requests.get(url)
            response.raise_for_status()
            
            story_ids = response.json()[:5]  # Get top 5 stories
            trends = []
            for story_id in story_ids:
                story_url = f"https://hacker-news.firebaseio.com/v0/item/{story_id}.json"
                story = requests.get(story_url).json()
                
                # Create a proper summary instead of showing score and URL
                title = story.get('title', '')
                score = story.get('score', 0)
                summary = f"This tech story has {score} points on Hacker News, indicating high community interest and discussion."
                
                trends.append({
                    'title': title.strip(),
                    'summary': summary,
                    'source': "Hacker News",
                    'url': story.get('url', f"https://news.ycombinator.com/item?id={story_id}")
                })
            return trends
        except Exception as e:
            logger.warning(f"Failed to scrape Hacker News: {e}")
            return []

    def scrape_additional_rss(self):
        """Scrape news from additional RSS feeds"""
        if not self.config['sources']['additional_rss']['enabled']:
            return []
        
        trends = []
        for feed in self.config['sources']['additional_rss']['feeds']:
            try:
                parsed = feedparser.parse(feed['url'])
                for entry in parsed.entries[:3]:
                    # Clean the description
                    description = entry.get('description', '')
                    if description:
                        soup = BeautifulSoup(description, 'html.parser')
                        clean_summary = soup.get_text(strip=True)
                        clean_summary = ' '.join(clean_summary.split())[:200] + '...' if len(clean_summary) > 200 else clean_summary
                    else:
                        clean_summary = f"Latest news from {feed['name']}"
                    
                    trends.append({
                        'title': entry.title.strip(),
                        'summary': clean_summary,
                        'source': feed['name'],
                        'url': entry.link
                    })
            except Exception as e:
                logger.warning(f"Failed to scrape {feed['name']} RSS: {e}")
        return trends

    def collect_trends(self):
        """Collect trends from all enabled sources"""
        logger.info("Collecting trending news...")
        
        self.trends = []
        self.trends.extend(self.scrape_google_news())
        self.trends.extend(self.scrape_reddit())
        self.trends.extend(self.scrape_hacker_news())
        self.trends.extend(self.scrape_additional_rss())
        
        # Shuffle and limit to max_trends
        random.shuffle(self.trends)
        self.trends = self.trends[:self.config['output']['max_trends']]
        
        logger.info(f"Collected {len(self.trends)} trending stories")
        return self.trends

    def generate_script(self):
        """Generate video script with timing information - FIXED VERSION"""
        if not self.trends:
            logger.error("No trends available to generate script")
            return []
        
        self.script = []
        
        # Generate all audio first to get actual durations
        self.generate_narration()
        
        # Now create script with actual audio durations
        current_time = 0
        
        # Add intro
        intro_duration = self.audio_durations[0] if self.audio_durations else self.config['video']['intro_duration']
        self.script.append({
            'type': 'intro',
            'start_time': current_time,
            'end_time': current_time + intro_duration,
            'text': f"Top {len(self.trends)} Trending News Stories\n{datetime.now().strftime('%B %d, %Y')}"
        })
        current_time += intro_duration
        
        # Add news items
        for i, trend in enumerate(self.trends, 1):
            audio_idx = i  # audio index for this segment
            segment_duration = self.audio_durations[audio_idx] if audio_idx < len(self.audio_durations) else self.config['video']['segment_duration']
            
            self.script.append({
                'type': 'news_item',
                'trend_index': i,
                'title': trend['title'],
                'summary': trend['summary'],
                'source': trend['source'],
                'start_time': current_time,
                'end_time': current_time + segment_duration,
                'image': trend.get('image', None)
            })
            current_time += segment_duration
        
        # Add outro
        outro_idx = len(self.trends) + 1
        outro_duration = self.audio_durations[outro_idx] if outro_idx < len(self.audio_durations) else self.config['video']['outro_duration']
        self.script.append({
            'type': 'outro',
            'start_time': current_time,
            'end_time': current_time + outro_duration,
            'text': "Thanks for watching!\nStay informed with our daily updates."
        })
        
        return self.script

    def render_script_item(self, frame, script_item, current_time, width, height):
        """Render text on frame based on script item"""
        # Calculate position based on time for animations
        time_progress = (current_time - script_item['start_time']) / max(script_item['end_time'] - script_item['start_time'], 0.1)
        
        # Set text properties
        font = cv2.FONT_HERSHEY_SIMPLEX
        color = tuple(self.config['video']['text_color'])
        highlight_color = tuple(self.config['video']['highlight_color'])
        scale = self.config['video']['font_scale']
        spacing = self.config['video']['line_spacing']
        margin = self.config['video']['margin']
        
        # Render different text based on script item type
        if script_item['type'] == 'intro':
            text = script_item['text'].split('\n')
            
            # Animate title entry
            y_pos = int(height * 0.4 + min(50 * time_progress * 3, 50))
            
            for i, line in enumerate(text):
                text_size = cv2.getTextSize(line, font, scale, 2)[0]
                x = (width - text_size[0]) // 2
                cv2.putText(frame, line, (x, y_pos + i * spacing), 
                           font, scale, color, 2, cv2.LINE_AA)
        
        elif script_item['type'] == 'news_item':
            # Render title (highlighted) - ensure it's clean
            title = f"{script_item['trend_index']}. {script_item['title']}"
            # Remove any remaining HTML entities or special characters
            title = title.replace('&nbsp;', ' ').replace('&amp;', '&').replace('&lt;', '<').replace('&gt;', '>')
            title_lines = textwrap.wrap(title, width=50)
            
            for i, line in enumerate(title_lines):
                text_size = cv2.getTextSize(line, font, scale, 2)[0]
                cv2.putText(frame, line, (margin, margin + text_size[1] + i * spacing), 
                           font, scale, highlight_color, 2, cv2.LINE_AA)
            
            # Render summary (wrapped text) - ensure it's clean
            summary = script_item['summary']
            # Clean any remaining HTML entities
            summary = summary.replace('&nbsp;', ' ').replace('&amp;', '&').replace('&lt;', '<').replace('&gt;', '>')
            summary_lines = textwrap.wrap(summary, width=60)
            start_y = margin + len(title_lines) * spacing + 60
            for i, line in enumerate(summary_lines[:4]):  # Limit to 4 lines to prevent overflow
                y = start_y + i * spacing
                if y < height - margin - 100:  # Don't go off screen
                    cv2.putText(frame, line, (margin, y), 
                               font, scale * 0.8, color, 1, cv2.LINE_AA)
            
            # Render source
            source = f"Source: {script_item['source']}"
            source_size = cv2.getTextSize(source, font, scale * 0.6, 1)[0]
            cv2.putText(frame, source, (width - margin - source_size[0], height - margin), 
                       font, scale * 0.6, color, 1, cv2.LINE_AA)
        
        elif script_item['type'] == 'outro':
            text = script_item['text'].split('\n')
            
            # Animate outro text
            y_pos = int(height * 0.5 - min(50 * (1 - time_progress) * 3, 50))
            
            for i, line in enumerate(text):
                text_size = cv2.getTextSize(line, font, scale, 2)[0]
                x = (width - text_size[0]) // 2
                cv2.putText(frame, line, (x, y_pos + i * spacing), 
                           font, scale, highlight_color, 2, cv2.LINE_AA)
        
        return frame

    def create_video(self):
        """Create enhanced video with narration and images"""
        if not self.script:
            logger.error("No script available for video creation")
            return None
        
        logger.info("Creating enhanced video...")
        
        # Create base video with OpenCV
        base_video_path = self.create_base_video()
        if not base_video_path:
            return None
            
        # Enhance with MoviePy (transitions, audio)
        final_video_path = self.enhance_video(base_video_path)
        
        logger.info(f"Final video created: {final_video_path}")
        return final_video_path
    
    def generate_narration(self):
        """Generate TTS audio for each script segment - FIXED VERSION"""
        logger.info("Generating AI narration...")
        self.audio_files = []
        self.audio_durations = []
        
        segments_text = []
        
        # Prepare text for intro
        segments_text.append(f"Here are the top {len(self.trends)} trending news stories for {datetime.now().strftime('%B %d %Y')}")
        
        # Prepare text for each news item
        for i, trend in enumerate(self.trends, 1):
            # Truncate very long titles and summaries for better audio
            title = trend['title'][:100] + "..." if len(trend['title']) > 100 else trend['title']
            summary = trend['summary'][:150] + "..." if len(trend['summary']) > 150 else trend['summary']
            text = f"Story {i}: {title}. {summary}"
            segments_text.append(text)
        
        # Prepare text for outro
        segments_text.append("Thanks for watching! Stay informed with our daily updates.")
        
        # Generate audio files
        for i, text in enumerate(segments_text):
            audio_path = os.path.join(self.config['output']['directory'], f"narration_{i}.mp3")
            try:
                tts = gTTS(text, lang='en', slow=False)
                tts.save(audio_path)
                
                # Get actual duration of the audio file
                audio_clip = AudioFileClip(audio_path)
                actual_duration = audio_clip.duration
                audio_clip.close()
                
                self.audio_files.append(audio_path)
                self.audio_durations.append(actual_duration)
                
                logger.info(f"Generated audio {i}: {actual_duration:.2f}s")
                
            except Exception as e:
                logger.warning(f"Failed to generate TTS for segment {i}: {e}")
                self.audio_files.append(None)
                self.audio_durations.append(5.0)  # Default duration
    
    def create_base_video(self):
        """Create the initial video with OpenCV"""
        width = self.config['video']['width']
        height = self.config['video']['height']
        fps = self.config['video']['fps']
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        video_path = os.path.join(self.config['output']['directory'], f"base_video_{timestamp}.mp4")
        
        fourcc = cv2.VideoWriter_fourcc(*'mp4v') # type: ignore
        video_writer = cv2.VideoWriter(video_path, fourcc, fps, (width, height))
        
        total_duration = max(item['end_time'] for item in self.script)
        total_frames = int(total_duration * fps)
        
        logger.info(f"Creating video with {total_frames} frames ({total_duration:.2f}s)")
        
        for frame_num in range(total_frames):
            current_time = frame_num / fps
            frame = self.create_enhanced_frame(current_time, width, height)
            video_writer.write(frame)
        
        video_writer.release()
        return video_path
    
    def create_enhanced_frame(self, current_time, width, height):
        """Create frame with images and better visuals"""
        frame = np.full((height, width, 3), self.config['video']['background_color'], dtype=np.uint8)
        current_script = next((s for s in self.script if s['start_time'] <= current_time < s['end_time']), None)
        
        if current_script:
            # Add background image if available
            if 'image' in current_script and current_script['image'] is not None:
                try:
                    img = cv2.resize(current_script['image'], (width, height))
                    frame = cv2.addWeighted(frame, 0.3, img, 0.7, 0)
                except Exception as e:
                    logger.warning(f"Couldn't add image: {e}")
            
            # Render text
            frame = self.render_script_item(frame, current_script, current_time, width, height)
        
        return frame
    
    def enhance_video(self, base_video_path):
        """Add audio and transitions with MoviePy - FIXED VERSION"""
        logger.info("Enhancing video with transitions and audio...")
        
        # Create video clip
        video_clip = VideoFileClip(base_video_path)
        
        # Add audio if available
        if any(self.audio_files):
            audio_clips = []
            current_start = 0
            
            for i, (audio_file, script_item) in enumerate(zip(self.audio_files, self.script)):
                if audio_file and os.path.exists(audio_file):
                    try:
                        audio_clip = AudioFileClip(audio_file)
                        # Use the actual start time from script
                        audio_clip = audio_clip.set_start(script_item['start_time'])
                        audio_clips.append(audio_clip)
                        logger.info(f"Added audio {i}: starts at {script_item['start_time']:.2f}s, duration {audio_clip.duration:.2f}s")
                    except Exception as e:
                        logger.warning(f"Failed to add audio {i}: {e}")
            
            if audio_clips:
                try:
                    # Create composite audio
                    final_audio = CompositeAudioClip(audio_clips)
                    
                    # Ensure audio doesn't exceed video duration
                    if final_audio.duration > video_clip.duration:
                        final_audio = final_audio.subclip(0, video_clip.duration)
                    
                    video_clip = video_clip.set_audio(final_audio)
                    logger.info(f"Audio composite created: {final_audio.duration:.2f}s")
                except Exception as e:
                    logger.error(f"Failed to create audio composite: {e}")
        
        # Add fade transitions
        final_clip = video_clip.fadein(0.5).fadeout(0.5) # type: ignore
        
        # Save final video
        final_path = base_video_path.replace("base_", "final_")
        
        try:
            final_clip.write_videofile(
                final_path, 
                codec='libx264', 
                audio_codec='aac', 
                threads=4,
                verbose=False,
                logger=None
            )
        except Exception as e:
            logger.error(f"Failed to write final video: {e}")
            return None
        
        # Cleanup
        if self.config['output']['cleanup']:
            for audio_file in self.audio_files:
                if audio_file and os.path.exists(audio_file):
                    try:
                        os.remove(audio_file)
                    except:
                        pass
            try:
                os.remove(base_video_path)
            except:
                pass
        
        return final_path
    
    def fetch_images_for_trends(self):
        """Fetch relevant images for each trend"""
        logger.info("Fetching images for trends...")
        pexels_api_key = self.config.get('apis', {}).get('pexels')
        
        if not pexels_api_key:
            logger.warning("No Pexels API key - skipping image download")
            return
            
        for trend in self.trends:
            try:
                query = trend['title'].split(':')[0] if ':' in trend['title'] else trend['title']
                # Clean query for better results
                query = ' '.join(query.split()[:3])  # Use first 3 words
                
                url = f"https://api.pexels.com/v1/search?query={query}&per_page=1"
                headers = {"Authorization": pexels_api_key}
                
                response = requests.get(url, headers=headers)
                if response.status_code == 200 and response.json().get('photos'):
                    img_url = response.json()['photos'][0]['src']['large']
                    img_data = requests.get(img_url).content
                    img = Image.open(io.BytesIO(img_data))
                    trend['image'] = cv2.cvtColor(np.array(img), cv2.COLOR_RGB2BGR)
                    logger.info(f"Fetched image for: {trend['title'][:50]}...")
            except Exception as e:
                logger.warning(f"Couldn't fetch image for '{trend['title'][:50]}...': {e}")

    def generate_video_pipeline(self):
        """Complete video generation pipeline"""
        try:
            # Step 1: Collect trending news
            self.collect_trends()
            
            # Step 2: Fetch images (optional)
            self.fetch_images_for_trends()
            
            # Step 3: Generate script with timing (this now generates audio first)
            self.generate_script()
            
            # Step 4: Create video
            return self.create_video()
        except Exception as e:
            logger.error(f"Video generation failed: {e}")
            return None

def main():
    print("🚀 Enhanced AI News Video Generator - FIXED VERSION")
    print("📡 Now with proper audio synchronization!")
    
    generator = AINewsVideoGenerator()
    video_path = generator.generate_video_pipeline()
    
    if video_path:
        print(f"\n🎬 Success! Enhanced video created: {video_path}")
    else:
        print("\n❌ Video generation failed. Check logs for details.")

if __name__ == "__main__":
    main()