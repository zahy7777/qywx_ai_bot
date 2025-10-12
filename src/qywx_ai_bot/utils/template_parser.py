"""Jinja2 模板解析工具"""
import os
from pathlib import Path
from jinja2 import Environment, FileSystemLoader, select_autoescape


def get_resource_path() -> Path:
    """获取 resource 目录的绝对路径"""
    # 获取当前文件所在目录的父目录（qywx_ai_bot 包目录）
    package_dir = Path(__file__).parent.parent
    resource_dir = package_dir / 'resource'
    
    if not resource_dir.exists():
        raise FileNotFoundError(f"Resource directory not found: {resource_dir}")
    
    return resource_dir


def get_template(template_name: str, **kwargs) -> str:
    """
    从 resource 目录加载并渲染 Jinja2 模板
    
    :param template_name: 模板文件名（相对于 resource 目录）
    :param kwargs: 传递给模板的变量
    :return: 渲染后的模板内容
    """
    resource_dir = get_resource_path()
    
    # 创建 Jinja2 环境
    env = Environment(
        loader=FileSystemLoader(str(resource_dir)),
        autoescape=select_autoescape(['html', 'xml']),
        trim_blocks=True,
        lstrip_blocks=True
    )
    
    # 加载模板
    template = env.get_template(template_name)
    
    # 渲染模板
    return template.render(**kwargs)

