"""核心异常定义"""

from fastapi import HTTPException, status


class BaseCustomException(HTTPException):
    """自定义异常基类"""

    def __init__(self, detail: str = None, status_code: int = None):
        self.detail = detail or self.default_detail
        self.status_code = status_code or self.default_status_code
        super().__init__(status_code=self.status_code, detail=self.detail)


class InvalidCredentialsException(BaseCustomException):
    """无效凭据异常"""
    default_status_code = status.HTTP_401_UNAUTHORIZED
    default_detail = "无效的用户名或密码"


class InactiveUserException(BaseCustomException):
    """用户未激活异常"""
    default_status_code = status.HTTP_403_FORBIDDEN
    default_detail = "用户账户未激活"


class InsufficientPermissionsException(BaseCustomException):
    """权限不足异常"""
    default_status_code = status.HTTP_403_FORBIDDEN
    default_detail = "权限不足，无法访问此资源"


class UserAlreadyExistsException(BaseCustomException):
    """用户已存在异常"""
    default_status_code = status.HTTP_409_CONFLICT
    default_detail = "用户已存在"


class UserNotFoundException(BaseCustomException):
    """用户未找到异常"""
    default_status_code = status.HTTP_404_NOT_FOUND
    default_detail = "用户不存在"


class WeakPasswordException(BaseCustomException):
    """弱密码异常"""
    default_status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "密码强度不足"


class InvalidTokenException(BaseCustomException):
    """无效令牌异常"""
    default_status_code = status.HTTP_401_UNAUTHORIZED
    default_detail = "无效或已过期的令牌"


class TokenExpiredException(BaseCustomException):
    """令牌过期异常"""
    default_status_code = status.HTTP_401_UNAUTHORIZED
    default_detail = "令牌已过期"


class RateLimitExceededException(BaseCustomException):
    """速率限制超出异常"""
    default_status_code = status.HTTP_429_TOO_MANY_REQUESTS
    default_detail = "请求过于频繁，请稍后再试"


class ValidationException(BaseCustomException):
    """验证异常"""
    default_status_code = status.HTTP_422_UNPROCESSABLE_ENTITY
    default_detail = "数据验证失败"


class DatabaseException(BaseCustomException):
    """数据库异常"""
    default_status_code = status.HTTP_500_INTERNAL_SERVER_ERROR
    default_detail = "数据库操作失败"


class EmailAlreadyExistsException(UserAlreadyExistsException):
    """邮箱已存在异常"""
    default_detail = "该邮箱已被注册"


class UsernameAlreadyExistsException(UserAlreadyExistsException):
    """用户名已存在异常"""
    default_detail = "该用户名已被使用"


class InvalidEmailException(ValidationException):
    """无效邮箱异常"""
    default_detail = "邮箱格式无效"


class InvalidUsernameException(ValidationException):
    """无效用户名异常"""
    default_detail = "用户名格式无效"


class PasswordMismatchException(ValidationException):
    """密码不匹配异常"""
    default_detail = "密码确认不匹配"


class CurrentPasswordIncorrectException(BaseCustomException):
    """当前密码错误异常"""
    default_status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "当前密码错误"


class RefreshTokenNotFoundException(BaseCustomException):
    """刷新令牌未找到异常"""
    default_status_code = status.HTTP_404_NOT_FOUND
    default_detail = "刷新令牌不存在或已被撤销"


class RefreshTokenExpiredException(TokenExpiredException):
    """刷新令牌过期异常"""
    default_detail = "刷新令牌已过期"


class InvalidRefreshTokenException(InvalidTokenException):
    """无效刷新令牌异常"""
    default_detail = "无效的刷新令牌"


# 课程相关异常
class CourseNotFoundException(BaseCustomException):
    """课程未找到异常"""
    default_status_code = status.HTTP_404_NOT_FOUND
    default_detail = "课程不存在"


# 订单相关异常
class OrderNotFoundException(BaseCustomException):
    """订单未找到异常"""
    default_status_code = status.HTTP_404_NOT_FOUND
    default_detail = "订单不存在"


class InvalidOrderStatusException(BaseCustomException):
    """无效订单状态异常"""
    default_status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "无效的订单状态"


# 支付相关异常
class PaymentNotFoundException(BaseCustomException):
    """支付未找到异常"""
    default_status_code = status.HTTP_404_NOT_FOUND
    default_detail = "支付记录不存在"


class InvalidPaymentStatusException(BaseCustomException):
    """无效支付状态异常"""
    default_status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "无效的支付状态"


class PaymentProcessingException(BaseCustomException):
    """支付处理异常"""
    default_status_code = status.HTTP_500_INTERNAL_SERVER_ERROR
    default_detail = "支付处理失败"


class PaymentError(BaseCustomException):
    """支付错误异常"""
    default_status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "支付操作失败"


# 优惠券相关异常
class CouponNotFoundException(BaseCustomException):
    """优惠券未找到异常"""
    default_status_code = status.HTTP_404_NOT_FOUND
    default_detail = "优惠券不存在"


class CouponExpiredException(BaseCustomException):
    """优惠券过期异常"""
    default_status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "优惠券已过期"


class CouponUsageLimitExceededException(BaseCustomException):
    """优惠券使用次数超限异常"""
    default_status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "优惠券使用次数已达上限"


class InsufficientOrderAmountException(BaseCustomException):
    """订单金额不足异常"""
    default_status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "订单金额不满足优惠券使用条件"


class CouponAlreadyUsedException(BaseCustomException):
    """优惠券已使用异常"""
    default_status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "优惠券已被使用"