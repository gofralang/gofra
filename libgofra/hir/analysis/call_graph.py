from collections.abc import Generator, Iterable, MutableMapping, MutableSequence
from dataclasses import dataclass, field

from libgofra.diagnostics import InternalCompilerError
from libgofra.hir.function import Function
from libgofra.hir.module import Module
from libgofra.hir.operator import FunctionCallOperand, Operator, OperatorType
from libgofra.lexer.tokens import TokenLocation


class CallGraphError(InternalCompilerError):
    """Call graph cannot be built: a compiler invariant was violated."""

    def __init__(self, msg: object, location: TokenLocation) -> None:
        super().__init__(f"failed to build call graph: {msg} (at {location})")
        self.msg = msg
        self.location = location


@dataclass
class CallSite:
    """Represents a specific location where a function is called/reference obtained."""

    # Who is calling
    caller: Function

    # Who is called
    callee: Function

    # HIR operator (FUNCTION_CALL, PUSH_FUNCTION_POINTER)
    instruction: Operator

    # Index of instruction within caller instruction set
    instruction_idx: int

    @property
    def is_direct_call(self) -> bool:
        """True when call is direct call to desired callee."""
        return self.instruction.type == OperatorType.FUNCTION_CALL

    @property
    def is_address_obtain(self) -> bool:
        """True when call site references taking address of that function."""
        return self.instruction.type == OperatorType.PUSH_FUNCTION_POINTER


@dataclass
class CallGraphNode:
    # Unique node identifier - an function which it holds
    function: Function

    # Node edges (caller, callee sites)
    incoming_edges: MutableSequence[CallSite] = field()
    outgoing_edges: MutableSequence[CallSite] = field()

    @property
    def has_incoming_direct_calls(self) -> bool:
        return any(edge.is_direct_call for edge in self.incoming_edges)

    @property
    def has_incoming_address_obtain(self) -> bool:
        return any(edge.is_address_obtain for edge in self.incoming_edges)

    @property
    def callers(self) -> list[Function]:
        """Unique callers, in order of first occurrence."""
        return list(dict.fromkeys(e.caller for e in self.incoming_edges))

    @property
    def callees(self) -> list[Function]:
        """Unique callees, in order of first occurrence."""
        return list(dict.fromkeys(e.callee for e in self.outgoing_edges))

    @property
    def is_root_node(self) -> bool:
        return not self.incoming_edges

    @property
    def is_self_recursive(self) -> bool:
        return any(e.callee is self.function for e in self.outgoing_edges)


class CallGraph:
    """Graph of every function in module and corresponding calls as edges."""

    _nodes: MutableMapping[Function, CallGraphNode]

    def __init__(self, module: Module, *, strict: bool = True) -> None:
        self.module = module
        self.strict = strict

        self._nodes = self._get_default_node_graph()
        self._analyze_calls()

    def get_node(self, function: Function) -> CallGraphNode:
        return self._nodes[function]

    def traverse_nodes(self) -> Iterable[CallGraphNode]:
        return self._nodes.values()

    def get_root_functions(self) -> Iterable[Function]:
        """Get root node functions which has no callers."""
        return (node.function for node in self._nodes.values() if node.is_root_node)

    ### Internal implementation

    def _get_default_node_graph(self) -> dict[Function, CallGraphNode]:
        """Fulfill nodes with their default nodes variant."""
        nodes: dict[Function, CallGraphNode] = {}

        # Assumes module dependencies resolving
        # TODO(@kirillzhosul): review full call graph structure with DCE / modules
        for module in self.module.visit_dependencies(include_self=True, _flatten=True):
            for function in module.functions.values():
                nodes[function] = CallGraphNode(
                    function,
                    incoming_edges=[],
                    outgoing_edges=[],
                )
        return nodes

    def _analyze_calls(self) -> None:
        """Traverse module functions and build whole call graph on it."""
        for module in self.module.visit_dependencies(include_self=True, _flatten=True):
            for caller in module.functions.values():
                for call_site in self._get_function_underlying_call_sites(
                    module,
                    caller,
                ):
                    self.get_node(call_site.caller).outgoing_edges.append(call_site)
                    self.get_node(call_site.callee).incoming_edges.append(call_site)

    def _get_function_underlying_call_sites(
        self,
        module: Module,
        caller: Function,
    ) -> Generator[CallSite]:
        for idx, operator in enumerate(caller.operators):
            if (callee := self._get_operator_callee_if_call(module, operator)) is None:
                continue
            yield CallSite(
                caller=caller,
                callee=callee,
                instruction=operator,
                instruction_idx=idx,
            )

    def _get_operator_callee_if_call(
        self,
        module: Module,
        operator: Operator,
    ) -> Function | None:
        # Possible later we may introduce visitor
        if operator.type not in (
            OperatorType.FUNCTION_CALL,
            OperatorType.PUSH_FUNCTION_POINTER,
        ):
            return None
        assert isinstance(operator.operand, FunctionCallOperand)
        callee = module.resolve_function_dependency(
            operator.operand.module,
            operator.operand.get_name(),
        )

        if not callee:
            if self.strict:
                msg = f"Unresolved callee at {operator.location} (stale after DCE?): {operator.operand}"
                raise CallGraphError(msg, location=operator.location)
            return None
        return callee
