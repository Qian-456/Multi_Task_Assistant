"""城市编码管理模块 - 从高德地图 adcode 文件加载城市编码映射.

支持根据城市名称（中文）自动查询对应的 adcode。
"""

from pathlib import Path
from typing import Dict

import pandas as pd


class CityCodeManager:
    """城市编码管理器.

    从 AMap_adcode_citycode.xlsx 加载城市编码数据，
    提供城市名称到 adcode 的查询功能。
    """

    def __init__(self, excel_path: str | None = None) -> None:
        """初始化城市编码管理器.

        Args:
            excel_path: Excel 文件路径，默认为项目根目录下的 AMap_adcode_citycode.xlsx
        """
        if excel_path is None:
            # 默认路径：项目根目录
            project_root = Path(__file__).parent.parent.parent
            excel_path = project_root / "AMap_adcode_citycode.xlsx"

        self._excel_path = Path(excel_path)
        self._city_to_adcode: Dict[str, str] = {}
        self._loaded = False

    def load(self) -> None:
        """从 Excel 文件加载城市编码数据."""
        if not self._excel_path.exists():
            # 文件不存在时使用内置的常用城市编码
            self._load_builtin()
            return

        try:
            df = pd.read_excel(self._excel_path)

            # 查找 adcode 和城市名称列
            cols = df.columns.tolist()
            adcode_col = None
            name_col = None

            # 查找列名
            for col in cols:
                col_lower = col.lower()
                if "adcode" in col_lower or "编码" in col:
                    adcode_col = col
                elif "name" in col_lower or "城市" in col:
                    name_col = col

            # 如果没找到，使用前两列
            if adcode_col is None or name_col is None:
                if len(cols) >= 2:
                    adcode_col, name_col = cols[0], cols[1]
                else:
                    self._load_builtin()
                    return

            # 加载数据
            for _, row in df.iterrows():
                adcode = str(row[adcode_col]).strip()
                city_name = str(row[name_col]).strip()
                if adcode and city_name and adcode != "nan" and city_name != "nan":
                    self._city_to_adcode[city_name] = adcode

            self._loaded = True

        except Exception as err:
            print(f"警告: 加载 Excel 文件失败 ({err})，使用内置城市编码")
            self._load_builtin()

    def _load_builtin(self) -> None:
        """加载内置的常用城市编码（作为后备）."""
        builtin_codes = {
            "北京": "110000", "上海市": "310000", "上海": "310000",
            "广州": "440100", "深圳": "440300", "杭州": "330100",
            "南京": "320100", "武汉": "420100", "西安": "610100",
            "成都": "510100", "重庆": "500000", "天津": "120000",
            "苏州": "320500", "长沙": "430100", "郑州": "410100",
        }
        self._city_to_adcode = builtin_codes.copy()
        self._loaded = True

    def get_adcode(self, city_name: str) -> str:
        """根据城市名称获取 adcode.

        匹配规则:
        1. 直接精确匹配
        2. 去掉"市"字后匹配
        3. 匹配失败则返回原值（让模型处理）

        Args:
            city_name: 城市名称（中文）

        Returns:
            adcode 字符串，如果未找到返回原值
        """
        if not self._loaded:
            self.load()

        # 1. 直接精确匹配
        if city_name in self._city_to_adcode:
            return self._city_to_adcode[city_name]

        # 2. 去掉"市"字后匹配
        if city_name.endswith("市"):
            city_without_suffix = city_name[:-1]
            if city_without_suffix in self._city_to_adcode:
                return self._city_to_adcode[city_without_suffix]

        # 3. 匹配失败，返回原值让模型自己处理
        return city_name


# 全局单例
_city_manager: CityCodeManager | None = None


def get_city_manager() -> CityCodeManager:
    """获取城市编码管理器单例."""
    global _city_manager
    if _city_manager is None:
        _city_manager = CityCodeManager()
        _city_manager.load()
    return _city_manager


# ==================== 测试代码 ====================

if __name__ == "__main__":
    manager = get_city_manager()

    # 测试查询
    test_cases = [
        "北京",      # 直接匹配
        "上海市",    # 带"市"字
        "广州",      # 直接匹配
        "杭州市",    # 带"市"字
        "不存在的城市",  # 匹配失败
    ]

    print("城市编码查询测试：")
    print("=" * 60)
    for city in test_cases:
        result = manager.get_adcode(city)
        print(f"输入: {city:15s} => 输出: {result}")
