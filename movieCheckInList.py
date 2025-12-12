#!/usr/bin/env python3
"""
Swarm APIを使用して映画館でのチェックイン履歴を取得し、
2025年に鑑賞した映画のリストを作成するスクリプト
"""

import os
import sys
import requests
from datetime import datetime
from typing import List, Dict, Optional


class SwarmMovieCheckInFetcher:
    """Swarm APIを使用して映画館のチェックイン情報を取得するクラス"""
    
    BASE_URL = "https://api.foursquare.com/v2"
    
    def __init__(self, access_token: str):
        """
        初期化
        
        Args:
            access_token: Foursquare/Swarm OAuth アクセストークン
        """
        self.access_token = access_token
        self.session = requests.Session()
        
    def get_checkins(self, limit: int = 250, offset: int = 0) -> Optional[Dict]:
        """
        ユーザーのチェックイン履歴を取得
        
        Args:
            limit: 取得する件数（最大250）
            offset: オフセット
            
        Returns:
            チェックイン情報のdict、エラー時はNone
        """
        endpoint = f"{self.BASE_URL}/users/self/checkins"
        params = {
            "oauth_token": self.access_token,
            "v": "20231201",  # APIバージョン
            "limit": limit,
            "offset": offset,
            "locale": "ja"  # 日本語でレスポンスを取得
        }
        
        try:
            response = self.session.get(endpoint, params=params)
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            print(f"APIリクエストエラー: {e}", file=sys.stderr)
            return None
    
    def fetch_all_checkins(self) -> List[Dict]:
        """
        すべてのチェックイン履歴を取得
        
        Returns:
            チェックイン情報のリスト
        """
        all_checkins = []
        offset = 0
        limit = 250
        
        while True:
            data = self.get_checkins(limit=limit, offset=offset)
            if not data or "response" not in data:
                break
                
            checkins = data["response"]["checkins"]["items"]
            if not checkins:
                break
                
            all_checkins.extend(checkins)
            offset += len(checkins)
            
            # 取得したデータが限界に達していない場合は終了
            if len(checkins) < limit:
                break
                
        return all_checkins
    
    def filter_movie_checkins_2025(self, checkins: List[Dict]) -> List[Dict]:
        """
        2025年の映画館でのチェックインのみをフィルタリング
        
        Args:
            checkins: チェックイン情報のリスト
            
        Returns:
            フィルタリングされたチェックイン情報のリスト
        """
        movie_checkins = []
        movie_categories = [
            "4bf58dd8d48988d17f941735",  # Movie Theater
            "56aa371be4b08b9a8d573532",  # Multiplex
            "4bf58dd8d48988d17e941735",  # Independent Movie Theater
            "5ae95d208a6f17002ce792b2",  # IMAX Theater
        ]
        
        for checkin in checkins:
            # チェックイン日時を確認
            checkin_time = checkin.get("createdAt", 0)
            checkin_date = datetime.fromtimestamp(checkin_time)
            
            # 2025年のチェックインかチェック
            if checkin_date.year != 2025:
                continue
            
            # 会場情報を取得
            venue = checkin.get("venue", {})
            if not venue:
                continue
            
            # カテゴリーを確認
            categories = venue.get("categories", [])
            is_movie_theater = any(
                cat.get("id") in movie_categories 
                for cat in categories
            )
            
            if is_movie_theater:
                movie_checkins.append(checkin)
        
        # 日時でソート（古い順）
        movie_checkins.sort(key=lambda x: x.get("createdAt", 0))
        
        return movie_checkins
    
    def extract_movie_info(self, checkins: List[Dict]) -> List[Dict]:
        """
        チェックイン情報から映画情報を抽出
        
        Args:
            checkins: チェックイン情報のリスト
            
        Returns:
            映画情報のリスト（連番、タイトル、映画館、日時）
        """
        movies = []
        
        for idx, checkin in enumerate(checkins, start=1):
            # チェックインID
            checkin_id = checkin.get("id", "不明")
            
            # 映画タイトルはコメントから取得
            shout = checkin.get("shout", "").strip()
            if not shout:
                shout = "(タイトル不明)"
            
            # 映画館名
            venue = checkin.get("venue", {})
            theater_name = venue.get("name", "不明な映画館")
            
            # チェックイン日時
            checkin_time = checkin.get("createdAt", 0)
            checkin_datetime = datetime.fromtimestamp(checkin_time)
            
            movies.append({
                "number": idx,
                "checkin_id": checkin_id,
                "title": shout,
                "theater": theater_name,
                "datetime": checkin_datetime
            })
        
        return movies
    
    def print_movie_list(self, movies: List[Dict]) -> None:
        """
        映画リストを標準出力
        
        Args:
            movies: 映画情報のリスト
        """
        if not movies:
            print("2025年の映画館チェックイン履歴が見つかりませんでした。")
            return
        
        print("=" * 80)
        print("2025年 映画鑑賞リスト")
        print("=" * 80)
        print()
        
        for movie in movies:
            print(f"{movie['number']:3d}. {movie['title']}")
            print(f"     映画館: {movie['theater']}")
            print(f"     日時: {movie['datetime'].strftime('%Y年%m月%d日 %H:%M')}")
            print(f"     チェックインID: {movie['checkin_id']}")
            print()
        
        print("=" * 80)
        print(f"合計: {len(movies)}本")
        print("=" * 80)


def main():
    """メイン関数"""
    # 環境変数からアクセストークンを取得
    access_token = os.environ.get("FOURSQUARE_ACCESS_TOKEN")
    
    if not access_token:
        print("エラー: FOURSQUARE_ACCESS_TOKEN 環境変数が設定されていません。", file=sys.stderr)
        print("", file=sys.stderr)
        print("使用方法:", file=sys.stderr)
        print("  export FOURSQUARE_ACCESS_TOKEN='your_access_token_here'", file=sys.stderr)
        print("  python movieCheckInList.py", file=sys.stderr)
        sys.exit(1)
    
    # フェッチャーを初期化
    fetcher = SwarmMovieCheckInFetcher(access_token)
    
    print("チェックイン履歴を取得中...", file=sys.stderr)
    checkins = fetcher.fetch_all_checkins()
    print(f"取得完了: {len(checkins)}件のチェックイン", file=sys.stderr)
    
    print("映画館のチェックインをフィルタリング中...", file=sys.stderr)
    movie_checkins = fetcher.filter_movie_checkins_2025(checkins)
    print(f"フィルタリング完了: {len(movie_checkins)}件の映画館チェックイン", file=sys.stderr)
    
    print("映画情報を抽出中...", file=sys.stderr)
    movies = fetcher.extract_movie_info(movie_checkins)
    
    print(file=sys.stderr)
    print("-" * 80, file=sys.stderr)
    print(file=sys.stderr)
    
    # 結果を標準出力
    fetcher.print_movie_list(movies)


if __name__ == "__main__":
    main()
