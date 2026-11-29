"""Bounded Boolean expression adapter: parse, never evaluate source text."""
import ast
import re


def request(text):
    if type(text) is not str or len(text)>512 or not text.endswith(' is'):
        raise ValueError('invalid expression')
    source=text[:-3].strip()
    if not re.fullmatch(r'(?:True|False|not|and|or|[() \t])+',source):
        raise ValueError('unsupported tokens')
    try:
        tree=ast.parse(source,mode='eval')
    except (SyntaxError,RecursionError) as exc:
        raise ValueError('invalid syntax') from exc
    count=0
    def visit(node,depth=0):
        nonlocal count
        count+=1
        if count>64 or depth>10: raise ValueError('expression bound')
        if isinstance(node,ast.Constant) and type(node.value) is bool:
            return node.value
        if isinstance(node,ast.UnaryOp) and isinstance(node.op,ast.Not):
            return ['not',visit(node.operand,depth+1)]
        if isinstance(node,ast.BoolOp) and isinstance(node.op,(ast.And,ast.Or)):
            if len(node.values)>10: raise ValueError('operand bound')
            op='and' if isinstance(node.op,ast.And) else 'or'
            terms=[visit(v,depth+1) for v in node.values]
            out=terms[0]
            for term in terms[1:]: out=[op,out,term]
            return out
        raise ValueError('unsupported AST')
    result=visit(tree.body)
    return {'operation':'entail','input':{'premises':[],'conclusion':result}}
