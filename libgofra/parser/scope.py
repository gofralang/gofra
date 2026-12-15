from collections.abc import MutableMapping

from libgofra.hir.function import Function
from libgofra.hir.module import Module
from libgofra.hir.variable import Variable
from libgofra.types import Type
from libgofra.types.generics import GenericParametrizedType
from libgofra.types.registry import TypeRegistry, build_default_type_registry

type NameHolder = Function | Variable[Type] | GenericParametrizedType | Type | Module


class Scope:
    parent: "Scope | None"
    functions: MutableMapping[str, Function]
    variables: MutableMapping[str, Variable]
    types: TypeRegistry
    modules: MutableMapping[str, Module]

    def __init__(self, parent: "Scope | None") -> None:
        self.parent = parent
        self.variables = {}
        self.functions = {}
        self.modules = {}
        self.types = build_default_type_registry() if parent is None else TypeRegistry()

    def lookup(self, name: str) -> NameHolder | None:
        if (h := self._lookup_local(name)) is not None:
            return h
        return self.parent.lookup(name) if self.parent else None

    @property
    def is_global(self) -> bool:
        return self.parent is None

    def declare_function(self, function: Function) -> Function:
        assert self._lookup_local(function.name) is None

        self.functions[function.name] = function

        return function

    def declare_type(
        self,
        name: str,
        type: Type | GenericParametrizedType,
    ) -> Type | GenericParametrizedType:
        assert self._lookup_local(name) is None

        self.types[name] = type
        return type

    def declare_variable(
        self,
        name: str,
        variable: Variable[Type],
    ) -> Variable[Type]:
        assert self._lookup_local(name) is None

        self.variables[name] = variable
        return variable

    def declare_module(self, name: str, module: Module) -> Module:
        assert self._lookup_local(name) is None
        self.modules[name] = module
        return module

    def _lookup_local(self, name: str) -> NameHolder | None:
        if name in self.variables:
            return self.variables[name]
        if name in self.functions:
            return self.functions[name]
        if name in self.types:
            return self.types[name]
        if name in self.modules:
            return self.modules[name]
        return None
