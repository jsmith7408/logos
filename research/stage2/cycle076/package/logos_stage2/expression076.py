"""Compile bounded integer expressions to native exact-rational composition; never eval."""
import ast
import re

OPS = {ast.Add:'add', ast.Sub:'subtract', ast.Mult:'multiply', ast.Div:'divide'}

def request(source):
    if type(source) is not str or len(source)>512:
        raise ValueError('expression length')
    source=source.strip()
    if source.endswith('='): source=source[:-1].rstrip()
    if not re.fullmatch(r'[0-9+*/() \t-]+',source):
        raise ValueError('unsupported token')
    try: tree=ast.parse(source,mode='eval')
    except (SyntaxError,RecursionError) as exc: raise ValueError('invalid expression') from exc
    steps=[]; nodes=0
    def emit(op,a,b):
        if len(steps)>=8: raise ValueError('operation bound')
        steps.append({'operation':op,'input':[a,b]})
        return {'$ref':[len(steps)-1,'value']}
    def visit(node,depth=0):
        nonlocal nodes
        nodes+=1
        if nodes>64 or depth>12: raise ValueError('expression bound')
        if isinstance(node,ast.Constant) and type(node.value) is int and node.value.bit_length()<=512:
            return node.value
        if isinstance(node,ast.UnaryOp) and type(node.op) in (ast.UAdd,ast.USub):
            value=visit(node.operand,depth+1)
            if isinstance(node.op,ast.UAdd): return value
            return -value if type(value) is int else emit('subtract',0,value)
        if isinstance(node,ast.BinOp) and type(node.op) in OPS:
            return emit(OPS[type(node.op)],visit(node.left,depth+1),visit(node.right,depth+1))
        raise ValueError('unsupported AST')
    root=visit(tree.body)
    if type(root) is int: emit('add',root,0)
    return {'operation':'compose','input':steps}
