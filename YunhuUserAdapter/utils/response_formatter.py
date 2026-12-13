import asyncio
import logging
from typing import Dict, Any, Optional


class ResponseFormatter:
    PLATFORM_NAME = "yunhu_user"
    
    @staticmethod
    def success(
        message_id: str = "",
        data: Optional[Dict] = None,
        raw_response: Optional[Dict] = None
    ) -> Dict[str, Any]:
        """
        生成成功响应
        
        :param message_id: 消息 ID
        :param data: 响应数据
        :param raw_response: 原始平台响应
        :return: OneBot12 标准响应
        """
        result_data = data
        if message_id and not result_data:
            result_data = {"message_id": message_id}
        elif message_id and result_data is None:
            result_data = {"message_id": message_id}
        elif not result_data and message_id:
            result_data = {"message_id": message_id}
        
        return {
            "status": "ok",
            "retcode": 0,
            "data": result_data or {},
            "message_id": message_id,
            "message": "",
            f"{ResponseFormatter.PLATFORM_NAME}_raw": raw_response or {}
        }
    
    @staticmethod
    def failed(
        code: int,
        message: str,
        raw_response: Optional[Dict] = None
    ) -> Dict[str, Any]:
        """
        生成失败响应
        
        :param code: 返回码（遵循 OneBot12 规范）
        :param message: 错误信息
        :param raw_response: 原始平台响应
        :return: OneBot12 标准响应
        """
        return {
            "status": "failed",
            "retcode": code,
            "data": None,
            "message_id": "",
            "message": message,
            f"{ResponseFormatter.PLATFORM_NAME}_raw": raw_response or {}
        }
    
    @staticmethod
    def from_platform_response(
        response: Dict[str, Any],
        fallback_message_id: str = ""
    ) -> Dict[str, Any]:
        """
        从云湖平台响应转换为 OneBot12 标准格式
        
        :param response: 云湖平台响应
        :param fallback_message_id: 备用消息 ID
        :return: OneBot12 标准响应
        """
        # 检查响应有效性（平台层异常响应统一 34100）
        if not response or not isinstance(response, dict):
            return ResponseFormatter.failed(
                34100,
                "无效的响应格式",
                str(response)
            )

        # 检查 status 字段；JSON 端点直接返回 {code, msg}
        status = response.get("status")
        if status and isinstance(status, dict):
            code = status.get("code")
            error_msg = status.get("msg", "未知错误")
        elif "code" in response:
            code = response.get("code")
            error_msg = response.get("msg", "未知错误")
        else:
            return ResponseFormatter.failed(
                34100,
                "响应缺少status字段",
                response
            )

        # 检查 code 字段
        if code is None:
            return ResponseFormatter.failed(
                34100,
                "响应缺少code字段",
                response
            )
        
        # 处理成功情况
        if code == 1:
            data = response.get("data", {})
            message_id = ""
            
            # 尝试从 data 中获取 message_id
            if data and isinstance(data, dict):
                message_id = data.get("message_id", "")
            elif isinstance(data, str):
                message_id = data
            
            # 优先使用 API 返回的 message_id，否则使用 fallback
            final_message_id = message_id or fallback_message_id
            
            return ResponseFormatter.success(
                message_id=final_message_id,
                data={"message_id": final_message_id} if final_message_id else {},
                raw_response=response
            )
        
        # 处理失败情况（平台业务失败统一 34100）
        else:
            return ResponseFormatter.failed(
                34100,
                error_msg,
                response
            )

    @staticmethod
    def error(error: Exception) -> Dict[str, Any]:
        """
        生成异常响应：连接/超时类异常 → 33001，其余 → 34100

        :param error: 异常对象
        :return: OneBot12 标准响应
        """
        network_errors = (asyncio.TimeoutError, ConnectionError, OSError)
        try:
            import aiohttp

            network_errors = network_errors + (aiohttp.ClientError,)
        except ImportError:
            # aiohttp 未安装时仅按内置异常类型分类（软降级）
            logging.getLogger(__name__).debug("aiohttp 不可用(网络异常分类仅用内置类型)")
        retcode = 33001 if isinstance(error, network_errors) else 34100
        return ResponseFormatter.failed(
            retcode,
            str(error),
            str(error)
        )