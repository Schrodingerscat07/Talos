#include "ResearchEnvironment.h"
#include "ResearchMotorAnim.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Dom/JsonObject.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Misc/FileHelper.h"
#include "Serialization/JsonSerializer.h"

namespace
{
FQuat LocalRotation(USkeletalMeshComponent* Mesh, int32 Index)
{
    const int32 Parent = Mesh->GetSkeletalMeshAsset()->GetRefSkeleton().GetParentIndex(Index);
    const FTransform Bone = Mesh->GetBoneTransform(Index);
    return Parent == INDEX_NONE ? Bone.GetRotation() : Bone.GetRelativeTransform(Mesh->GetBoneTransform(Parent)).GetRotation();
}
TArray<TSharedPtr<FJsonValue>> QuatArray(const FQuat& Q)
{
    return {MakeShared<FJsonValueNumber>(Q.X), MakeShared<FJsonValueNumber>(Q.Y), MakeShared<FJsonValueNumber>(Q.Z), MakeShared<FJsonValueNumber>(Q.W)};
}

double RotationComponentDegrees(FQuat Delta, const FVector& Axis)
{
    if (Delta.W < 0) Delta = Delta * -1.0;
    return FMath::RadiansToDegrees(Delta.ToRotationVector() | Axis);
}
}

void AResearchEnvironment::SetupMotor()
{
    FString Path;
    bMotorRequested = FParse::Value(FCommandLine::Get(), TEXT("ERLMotorMap="), Path);
    if (!bMotorRequested) return;
    MotorError = TEXT("invalid_motor_mapping");
    FString Text, Format, Component;
    if (!FFileHelper::LoadFileToString(Text, *Path) || Text.Len() > 65536 ||
        !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text), MotorMapping) || !MotorMapping ||
        !MotorMapping->TryGetStringField(TEXT("format"), Format) ||
        !MotorMapping->TryGetStringField(TEXT("body_component"), Component)) return;
    bMultiAxisMotor = Format == TEXT("talos-motor-map/1.1");
    if ((!bMultiAxisMotor && Format != TEXT("talos-motor-map/1.0")) ||
        MotorMapping->Values.Num() != (bMultiAxisMotor ? 4 : 3)) return;
    if (!AnimatedBody || Component!=AnimatedBody->GetName() || Profile.AnimationMode!=TEXT("clips") || Locomotion.Num()!=5 || Locomotion.Contains(nullptr))
    { MotorError=TEXT("motor_requires_selected_body_and_compatible_clips"); return; }
    const TArray<TSharedPtr<FJsonValue>>* Entries=nullptr;
    if (!MotorMapping->TryGetArrayField(TEXT("channels"), Entries) || Entries->Num()<1 || Entries->Num()>64) return;
    TArray<FResearchMotorChannel> Channels;
    TSet<FString> Names;
    TMap<FName, TArray<FVector>> AxesByBone;
    if (bMultiAxisMotor)
    {
        const TArray<TSharedPtr<FJsonValue>>* Landmarks = nullptr;
        if (!MotorMapping->TryGetArrayField(TEXT("landmarks"), Landmarks) || Landmarks->Num() > 64) return;
        for (const auto& Entry : *Landmarks)
        {
            if (Entry->Type != EJson::String) return;
            const FName Bone(*Entry->AsString());
            if (AnimatedBody->GetBoneIndex(Bone) == INDEX_NONE || MotorLandmarks.Contains(Bone)) return;
            MotorLandmarks.Add(Bone);
        }
    }
    for (const auto& Entry : *Entries)
    {
        if (Entry->Type!=EJson::Object) return;
        auto O=Entry->AsObject(); FResearchMotorChannel C; FString Bone;
        const TArray<TSharedPtr<FJsonValue>>* Axis=nullptr;
        const bool bHasMinimum = bMultiAxisMotor && O->HasField(TEXT("min_deg"));
        if (O->Values.Num()!=(bHasMinimum ? 6 : 5) || !O->TryGetStringField(TEXT("name"),C.Name) || C.Name.IsEmpty() || Names.Contains(C.Name.ToLower()) ||
            !O->TryGetStringField(TEXT("bone"),Bone) || !O->TryGetArrayField(TEXT("axis"),Axis) || Axis->Num()!=3 ||
            !O->HasTypedField<EJson::Number>(TEXT("limit_deg")) || !O->TryGetNumberField(TEXT("limit_deg"),C.Limit) ||
            !O->HasTypedField<EJson::Number>(TEXT("rate_deg_s")) || !O->TryGetNumberField(TEXT("rate_deg_s"),C.Rate) ||
            !FMath::IsFinite(C.Limit) || C.Limit<=0 || C.Limit>90 || !FMath::IsFinite(C.Rate) || C.Rate<=0 || C.Rate>360) return;
        C.Minimum = -C.Limit;
        if (bHasMinimum && (!O->HasTypedField<EJson::Number>(TEXT("min_deg")) ||
            !O->TryGetNumberField(TEXT("min_deg"), C.Minimum) || !FMath::IsFinite(C.Minimum) ||
            C.Minimum < -90 || C.Minimum > 0)) return;
        for(int32 I=0;I<3;++I) {double V; if((*Axis)[I]->Type!=EJson::Number || !(*Axis)[I]->TryGetNumber(V) || !FMath::IsFinite(V)) return; C.Axis[I]=V;}
        if (!FMath::IsNearlyEqual(C.Axis.SizeSquared(),1.0,0.0001)) return;
        C.Bone=FName(*Bone); C.MeshIndex=AnimatedBody->GetBoneIndex(C.Bone);
        if (C.MeshIndex == INDEX_NONE) {MotorError=TEXT("missing_motor_bone");return;}
        auto& Axes = AxesByBone.FindOrAdd(C.Bone);
        for (const FVector& Existing : Axes)
            if (!bMultiAxisMotor || FMath::Abs(Existing | C.Axis) > 0.0001)
            {MotorError=TEXT("duplicate_or_nonorthogonal_motor_axis");return;}
        Axes.Add(C.Axis);
        Names.Add(C.Name.ToLower()); Channels.Add(C);
    }
    // Pin the diagnostic to LOD0 so configured finger bones cannot be dropped by
    // distance-dependent LOD selection. Other LODs require separate validation.
    AnimatedBody->SetForcedLOD(1);
    AnimatedBody->SetAnimInstanceClass(UResearchMotorAnim::StaticClass());
    MotorAnim=Cast<UResearchMotorAnim>(AnimatedBody->GetAnimInstance());
    if(!MotorAnim) {MotorError=TEXT("motor_anim_instance_failed");return;}
    MotorAnim->Channels=Channels;
    UpdateAnimation();
    for(const auto& C:Channels) MotorNeutral.Add(LocalRotation(AnimatedBody,C.MeshIndex));
    MotorError.Empty();
}

void AResearchEnvironment::SampleMotorSenses()
{
    if (!bMotorSenses || !MotorAnim || !bMultiAxisMotor ||
        MotorNeutral.Num() != MotorAnim->Channels.Num()) return;
    const bool bReset = StepIndex == 0 || SensedAngles.Num() != MotorNeutral.Num();
    SensedAngles.SetNumZeroed(MotorNeutral.Num());
    SensedVelocities.SetNumZeroed(MotorNeutral.Num());
    for (int32 I = 0; I < MotorNeutral.Num(); ++I)
    {
        const auto& C = MotorAnim->Channels[I];
        const FQuat Actual = LocalRotation(AnimatedBody, C.MeshIndex);
        const double Angle = RotationComponentDegrees((MotorNeutral[I].Inverse() * Actual).GetNormalized(), C.Axis);
        SensedVelocities[I] = bReset ? 0 : (Angle - SensedAngles[I]) / StepSeconds;
        SensedAngles[I] = Angle;
    }
}

TSharedRef<FJsonObject> AResearchEnvironment::JointObservation() const
{
    auto Joints = MakeShared<FJsonObject>();
    auto Angles = MakeShared<FJsonObject>();
    auto Velocities = MakeShared<FJsonObject>();
    for (int32 I = 0; I < SensedAngles.Num(); ++I)
    {
        const FString& Name = MotorAnim->Channels[I].Name;
        Angles->SetNumberField(Name, SensedAngles[I]);
        Velocities->SetNumberField(Name, SensedVelocities[I]);
    }
    Joints->SetStringField(TEXT("format"), TEXT("talos-joint-senses/1.0"));
    Joints->SetObjectField(TEXT("angle_deg"), Angles);
    Joints->SetObjectField(TEXT("velocity_deg_s"), Velocities);
    return Joints;
}

TSharedRef<FJsonObject> AResearchEnvironment::DescribeMotor() const
{
    auto D=MakeShared<FJsonObject>();
    D->SetStringField(TEXT("protocol"),TEXT("erl/1.0"));
    D->SetStringField(TEXT("format"),TEXT("talos-motor-state/1.0"));
    D->SetBoolField(TEXT("enabled"),bMotorRequested);
    D->SetBoolField(TEXT("ready"),MotorAnim && MotorError.IsEmpty());
    D->SetStringField(TEXT("error"),MotorError);
    D->SetStringField(TEXT("mode"),TEXT("local_axis_offsets_over_frozen_supplied_idle_before_post_process"));
    D->SetStringField(TEXT("scope"),TEXT("privileged_motor_diagnostic_not_policy_sensor"));
    D->SetNumberField(TEXT("forced_lod"),0);
    D->SetStringField(TEXT("episode_id"),Episode); D->SetNumberField(TEXT("step_index"),StepIndex);
    if(MotorMapping) D->SetObjectField(TEXT("mapping"),MotorMapping);
    if (bMultiAxisMotor && MotorAnim)
    {
        auto Points = MakeShared<FJsonObject>();
        for (const FName& Bone : MotorLandmarks)
        {
            const FVector P = GetActorTransform().InverseTransformPosition(AnimatedBody->GetBoneLocation(Bone));
            Points->SetArrayField(Bone.ToString(), {MakeShared<FJsonValueNumber>(P.X),
                MakeShared<FJsonValueNumber>(P.Y), MakeShared<FJsonValueNumber>(P.Z)});
        }
        D->SetObjectField(TEXT("landmarks_actor_cm"), Points);
    }
    TArray<TSharedPtr<FJsonValue>> Values;
    if(MotorAnim) for(int32 I=0;I<MotorAnim->Channels.Num();++I)
    {
        const auto& C=MotorAnim->Channels[I]; auto O=MakeShared<FJsonObject>();
        O->SetStringField(TEXT("name"),C.Name); O->SetStringField(TEXT("bone"),C.Bone.ToString());
        O->SetNumberField(TEXT("requested_deg"),C.Degrees);
        const FQuat Actual=LocalRotation(AnimatedBody,C.MeshIndex);
        O->SetArrayField(TEXT("evaluated_local_quat_xyzw"),QuatArray(Actual));
        if(MotorNeutral.IsValidIndex(I))
        {
            FQuat Delta=(MotorNeutral[I].Inverse()*Actual).GetNormalized();
            O->SetArrayField(TEXT("neutral_local_quat_xyzw"),QuatArray(MotorNeutral[I]));
            if (bMultiAxisMotor)
            {
                O->SetNumberField(TEXT("measured_axis_delta_deg"), RotationComponentDegrees(Delta, C.Axis));
                const FQuat BoneInActor = GetActorQuat().Inverse() * AnimatedBody->GetBoneQuaternion(C.Bone);
                O->SetArrayField(TEXT("evaluated_actor_quat_xyzw"), QuatArray(BoneInActor));
            }
            else
                O->SetNumberField(TEXT("measured_axis_delta_deg"),FRotator::NormalizeAxis(FMath::RadiansToDegrees(2*FMath::Atan2(FVector(Delta.X,Delta.Y,Delta.Z)|C.Axis,Delta.W))));
        }
        Values.Add(MakeShared<FJsonValueObject>(O));
    }
    D->SetArrayField(TEXT("channels"),Values); return D;
}

bool AResearchEnvironment::ApplyMotor(const TSharedPtr<FJsonObject>& Data, FString& Error, int32& Code, bool bValidateOnly)
{
    Code=400; Error=TEXT("invalid_motor_command");
    if(!MotorAnim || !MotorError.IsEmpty()) {Code=503;Error=TEXT("motor_not_ready");return false;}
    FString Format, ExpectedEpisode; double ExpectedStep;
    const TSharedPtr<FJsonObject>* Targets=nullptr;
    if(Data->Values.Num()!=4 || !Data->TryGetStringField(TEXT("format"),Format) || Format!=TEXT("talos-motor-command/1.0") ||
       !Data->TryGetStringField(TEXT("episode_id"),ExpectedEpisode) || !Data->HasTypedField<EJson::Number>(TEXT("expected_step")) ||
       !Data->TryGetNumberField(TEXT("expected_step"),ExpectedStep) || !FMath::IsFinite(ExpectedStep) ||
       !Data->TryGetObjectField(TEXT("targets_deg"),Targets) || (*Targets)->Values.Num()!=MotorAnim->Channels.Num()) return false;
    TArray<double> Values;
    for(const auto& C:MotorAnim->Channels)
    {
        double V;
        if(!(*Targets)->HasTypedField<EJson::Number>(C.Name) || !(*Targets)->TryGetNumberField(C.Name,V) || !FMath::IsFinite(V) || V<C.Minimum || V>C.Limit) return false;
        if(FMath::Abs(V-C.Degrees)>C.Rate*StepSeconds+0.00001) {Error=TEXT("motor_rate_limit_exceeded");return false;}
        Values.Add(V);
    }
    if(ExpectedEpisode!=Episode || ExpectedStep!=StepIndex || StepIndex>=MaxSteps) {Code=409;Error=TEXT("episode_or_step_conflict");return false;}
    if(bValidateOnly)return true;
    // Commit only after all channels and ordering constraints have passed.
    for(int32 I=0;I<Values.Num();++I) MotorAnim->Channels[I].Degrees=Values[I];
    LastVelocity=FVector::ZeroVector; bBlocked=false; LastHitActor.Empty(); ++StepIndex;
    UpdateAnimation(); return true;
}
