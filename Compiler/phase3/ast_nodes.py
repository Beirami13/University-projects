# کلاس پایه تمام گره‌های درخت AST
class ASTNode:
    pass


# کل برنامه و همه دستورهای سطح اصلی
class ProgramNode(ASTNode):
    def __init__(self, statements):
        self.statements = statements


# دستورهای داخل یک بلوک مثل if، حلقه یا تابع
class BlockNode(ASTNode):
    def __init__(self, statements):
        self.statements = statements


# نمایش اعداد صحیح مثل 10 و 25
class NumberNode(ASTNode):
    def __init__(self, value):
        self.value = value


# نمایش اعداد اعشاری مثل 3.14 و 2.5
class FloatNode(ASTNode):
    def __init__(self, value):
        self.value = value


# نمایش رشته‌ها مثل "Hello"
class StringNode(ASTNode):
    def __init__(self, value):
        self.value = value


# نمایش کاراکترها مثل 'A'
class CharNode(ASTNode):
    def __init__(self, value):
        self.value = value


# نمایش مقادیر منطقی true و false
class BooleanNode(ASTNode):
    def __init__(self, value):
        self.value = value


# نمایش نام متغیرها مثل x و age
class IdentifierNode(ASTNode):
    def __init__(self, name):
        self.name = name


# نمایش عملیات دوتایی مثل جمع، تفریق، ضرب و مقایسه
class BinaryOpNode(ASTNode):
    def __init__(self, left, operator, right):
        self.left = left
        self.operator = operator
        self.right = right


# نمایش عملیات یک‌طرفه مثل منفی کردن یا NOT
class UnaryOpNode(ASTNode):
    def __init__(self, operator, operand):
        self.operator = operator
        self.operand = operand


# نمایش فراخوانی تابع مثل calculate(10, 20)
class FunctionCallNode(ASTNode):
    def __init__(self, name, arguments):
        self.name = name
        self.arguments = arguments


# نمایش آرایه و عناصر داخل آن مثل [10, 20, 30]
class ArrayLiteralNode(ASTNode):
    def __init__(self, elements):
        self.elements = elements


# نمایش دسترسی به یک عنصر آرایه مثل numbers[0]
class ArrayAccessNode(ASTNode):
    def __init__(self, array, index):
        self.array = array
        self.index = index


# تعریف متغیر همراه با نوع داده و مقدار اولیه احتمالی
class VariableDeclarationNode(ASTNode):
    def __init__(self, data_type, identifier, initializer=None):
        self.data_type = data_type
        self.identifier = identifier
        self.initializer = initializer


# اختصاص دادن یک مقدار یا عبارت به متغیر
class AssignmentNode(ASTNode):
    def __init__(self, identifier, expression):
        self.identifier = identifier
        self.expression = expression


# نگهداری یک شاخه شرطی شامل شرط و بدنه آن
class IfBranchNode(ASTNode):
    def __init__(self, condition, body):
        self.condition = condition
        self.body = body


# نمایش ساختار کامل if، elif و else
class IfNode(ASTNode):
    def __init__(self, branches, else_body=None):
        self.branches = branches
        self.else_body = else_body


# نمایش حلقه while همراه با شرط و بدنه
class WhileNode(ASTNode):
    def __init__(self, condition, body):
        self.condition = condition
        self.body = body


# نمایش حلقه for همراه با مقداردهی اولیه، شرط، به‌روزرسانی و بدنه
class ForNode(ASTNode):
    def __init__(self, initialization, condition, update, body):
        self.initialization = initialization
        self.condition = condition
        self.update = update
        self.body = body


# نمایش حلقه foreach برای پیمایش عناصر یک مجموعه
class ForeachNode(ASTNode):
    def __init__(self, variable, iterable, body):
        self.variable = variable
        self.iterable = iterable
        self.body = body


# نمایش پارامتر ورودی تابع همراه با نوع و نام آن
class ParameterNode(ASTNode):
    def __init__(self, data_type, name):
        self.data_type = data_type
        self.name = name


# نمایش تعریف تابع شامل نام، پارامترها و بدنه
class FunctionDeclarationNode(ASTNode):
    def __init__(self, name, parameters, body):
        self.name = name
        self.parameters = parameters
        self.body = body


# نمایش دستور چاپ یک عبارت
class PrintNode(ASTNode):
    def __init__(self, expression):
        self.expression = expression


# نمایش دستور دریافت ورودی از کاربر
class InputNode(ASTNode):
    def __init__(self):
        pass


# نمایش دستور بازگشت از تابع همراه با مقدار بازگشتی احتمالی
class ReturnNode(ASTNode):
    def __init__(self, expression=None):
        self.expression = expression


# نمایش دستور خروج فوری از حلقه
class BreakNode(ASTNode):
    pass


# نمایش دستور رفتن به تکرار بعدی حلقه
class ContinueNode(ASTNode):
    pass
